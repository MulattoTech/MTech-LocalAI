"""Adversarial offline transport fixtures; no Docker or service is contacted."""
import contextlib
import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from unittest import mock

import offline_admission as admission


PRIVATE = "fixture-private-value-never-disclose-7d18"


def archive(*members, archive_format=tarfile.USTAR_FORMAT):
    """Build independent, ordinary tar inputs rather than collector encodings."""
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=archive_format) as writer:
        for item in members:
            if len(item) == 2:
                name, body = item
                info = tarfile.TarInfo(name)
                info.size = len(body)
            else:
                info, body, _ = item
            writer.addfile(info, io.BytesIO(body))
    return stream.getvalue()


def child(code, *arguments):
    return [sys.executable, "-I", "-S", "-B", "-c", code, *arguments]


class ErrorAssertions:
    def blocked(self, operation):
        with self.assertRaises(admission.AdmissionError) as caught:
            operation()
        message = str(caught.exception)
        self.assertLessEqual(len(message), 240)
        self.assertNotIn(PRIVATE, message)
        self.assertNotIn("Traceback", message)
        return caught.exception


class ExactTarTests(ErrorAssertions, unittest.TestCase):
    def read(self, raw, name="settings.json", limit=8192):
        return admission.read_exact_tar(raw, name, max_file_bytes=limit)

    def test_one_regular_ustar_file_round_trips_binary_bytes(self):
        payload = b"\x00\xff" + PRIVATE.encode() + b"\r\n"
        raw = archive(("settings.json", payload))
        self.assertEqual(self.read(raw), payload)
        self.assertEqual(self.read(archive(("settings.json", b""))), b"")

    def test_exact_member_name_is_required(self):
        self.blocked(lambda: self.read(archive(("other.json", PRIVATE.encode()))))

    def test_matching_but_unsafe_names_never_become_allowed(self):
        names = (
            "../settings.json", "/settings.json", "./settings.json",
            "dir/settings.json", "dir/../settings.json", "C:/settings.json",
            r"C:\settings.json", r"dir\settings.json",
        )
        for name in names:
            with self.subTest(name=name):
                self.blocked(lambda: self.read(archive((name, b"{}")), name))

    def test_nonregular_members_are_rejected_without_touching_link_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "outside-evidence"
            target.write_bytes(PRIVATE.encode())
            for member_type in (
                tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE,
                tarfile.CHRTYPE, tarfile.BLKTYPE, tarfile.FIFOTYPE,
                tarfile.GNUTYPE_SPARSE,
            ):
                with self.subTest(member_type=member_type):
                    info = tarfile.TarInfo("settings.json")
                    info.type = member_type
                    info.linkname = str(target)
                    raw = archive((info, b"", None))
                    self.blocked(lambda: self.read(raw))
                    self.assertEqual(target.read_bytes(), PRIVATE.encode())
            self.assertEqual([p.name for p in Path(directory).iterdir()],
                             ["outside-evidence"])

    def test_duplicate_or_additional_members_are_rejected(self):
        for raw in (
            archive(("settings.json", b"{}"), ("settings.json", b"{}")),
            archive(("settings.json", b"{}"), ("private.txt", PRIVATE.encode())),
            archive(("private.txt", PRIVATE.encode()), ("settings.json", b"{}")),
        ):
            with self.subTest(raw_size=len(raw)):
                self.blocked(lambda: self.read(raw))

    def test_extended_and_nonustar_headers_are_not_silently_interpreted(self):
        info = tarfile.TarInfo("settings.json")
        info.size = 2
        info.pax_headers = {"comment": PRIVATE}
        pax = archive((info, b"{}", None), archive_format=tarfile.PAX_FORMAT)
        gnu = archive(("settings.json", b"{}"), archive_format=tarfile.GNU_FORMAT)
        for raw in (pax, gnu):
            with self.subTest(format=raw[257:265]):
                self.blocked(lambda: self.read(raw))

    def test_unsupported_ustar_version_is_rejected_even_with_valid_checksum(self):
        raw = bytearray(archive(("settings.json", b"{}")))
        raw[263:265] = b"99"
        raw[148:156] = b" " * 8
        raw[148:156] = ("%06o\0 " % sum(raw[:512])).encode("ascii")
        self.blocked(lambda: self.read(bytes(raw)))

    def test_corrupt_header_and_truncated_payload_or_terminator_are_rejected(self):
        good = archive(("settings.json", b"0123456789"))
        checksum = bytearray(good)
        checksum[0] ^= 1
        for label, raw in (
            ("checksum", bytes(checksum)),
            ("short_header", good[:511]),
            ("short_body", good[:515]),
            ("no_terminator", good[:1024]),
            ("single_zero_block", good[:1536]),
        ):
            with self.subTest(label=label):
                self.blocked(lambda: self.read(raw))

    def test_trailing_nonzero_data_and_concatenated_archive_are_rejected(self):
        good = archive(("settings.json", b"{}"))
        for raw in (
            good + PRIVATE.encode(),
            good + archive(("settings.json", b'{"different":true}')),
        ):
            self.blocked(lambda: self.read(raw))

    def test_file_and_outer_archive_caps_apply_before_returning_data(self):
        self.blocked(lambda: self.read(archive(("settings.json", b"x" * 8193))))
        self.blocked(lambda: self.read(
            archive(("settings.json", b"{}")) + b"\x00" * (1024 * 1024),
            limit=1024,
        ))
        oversized = tarfile.TarInfo("settings.json")
        oversized.size = 512 * 1024 * 1024
        raw = oversized.tobuf(format=tarfile.USTAR_FORMAT) + b"\x00" * 1024
        self.blocked(lambda: self.read(raw))


class BoundedProcessTests(ErrorAssertions, unittest.TestCase):
    def invoke(self, argv, *, timeout=1.5, stdout_limit=1024, stderr_limit=1024):
        return admission.run_bounded(
            argv, timeout_seconds=timeout, max_stdout_bytes=stdout_limit,
            max_stderr_bytes=stderr_limit,
        )

    def assert_terminated(self, code, *, timeout=0.2, stdout_limit=1024,
                          stderr_limit=1024, ceiling=2.0):
        owned = []
        before_threads = {thread.ident for thread in threading.enumerate()}
        actual_popen = subprocess.Popen

        def record(*args, **kwargs):
            process = actual_popen(*args, **kwargs)
            owned.append(process)
            return process

        started = time.monotonic()
        with mock.patch("subprocess.Popen", side_effect=record):
            error = self.blocked(lambda: self.invoke(
                child(code), timeout=timeout, stdout_limit=stdout_limit,
                stderr_limit=stderr_limit,
            ))
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, ceiling, "The whole child operation was not bounded")
        self.assertEqual(len(owned), 1)
        for process in owned:
            try:
                self.assertIsNotNone(process.poll(), "Owned child remained alive")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=2)
        leaked = [thread.name for thread in threading.enumerate()
                  if thread.ident not in before_threads and thread.is_alive()]
        self.assertEqual(leaked, [], "Reader threads outlived the bounded call")
        return error

    def test_binary_stdout_is_returned_without_printing_private_stderr(self):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = self.invoke(child(
                "import sys; sys.stderr.write(" + repr(PRIVATE) + "); "
                "sys.stdout.buffer.write(bytes([0,255,10]))"
            ))
        self.assertEqual(result, b"\x00\xff\n")
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(errors.getvalue(), "")

    def test_stdin_is_closed_and_arguments_are_not_shell_evaluated(self):
        self.assertEqual(
            self.invoke(child(
                "import sys; sys.stdout.write('EOF' if not sys.stdin.buffer.read() "
                "else 'UNEXPECTED_INPUT')"
            )),
            b"EOF",
        )
        literal = "literal argument; $(not-an-executable)"
        self.assertEqual(
            self.invoke(child("import sys; sys.stdout.write(sys.argv[1])", literal)),
            literal.encode(),
        )

    def test_nonzero_exit_never_discloses_either_child_stream(self):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            first = self.blocked(lambda: self.invoke(child(
                "import sys; sys.stdout.write(" + repr(PRIVATE) + "); "
                "sys.stderr.write(" + repr(PRIVATE) + "); sys.exit(7)"
            )))
            second = self.blocked(lambda: self.invoke(child("raise SystemExit(9)")))
        self.assertEqual(str(first), str(second), "Native details escaped generic errors")
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(errors.getvalue(), "")

    def test_no_output_child_has_a_whole_operation_deadline_and_is_reaped(self):
        self.assert_terminated("import time; time.sleep(10)")

    def test_trickling_stdout_cannot_reset_the_operation_deadline(self):
        self.assert_terminated(
            "import sys,time\n"
            "for _ in range(1000):\n"
            " sys.stdout.buffer.write(b'x'); sys.stdout.buffer.flush(); time.sleep(.02)\n"
        )

    def test_trickling_stderr_cannot_reset_the_operation_deadline(self):
        self.assert_terminated(
            "import sys,time\n"
            "for _ in range(1000):\n"
            " sys.stderr.buffer.write(b'x'); sys.stderr.buffer.flush(); time.sleep(.02)\n"
        )

    def test_stdout_flood_hits_its_cap_and_is_reaped(self):
        self.assert_terminated(
            "import sys,time; sys.stdout.buffer.write(b'x'*65536); "
            "sys.stdout.buffer.flush(); time.sleep(10)",
            timeout=1.5, stdout_limit=1024,
        )

    def test_stderr_flood_hits_its_cap_without_waiting_for_stdout(self):
        self.assert_terminated(
            "import sys,time; sys.stderr.buffer.write(b'x'*65536); "
            "sys.stderr.buffer.flush(); time.sleep(10)",
            timeout=1.5, stderr_limit=32,
        )

    def test_nonfinite_and_nonpositive_deadlines_never_launch_a_child(self):
        for timeout in (float("nan"), float("inf"), float("-inf"), 0, -0.1, 10 ** 1000):
            with self.subTest(timeout=timeout), mock.patch("subprocess.Popen") as start:
                self.blocked(lambda: self.invoke(child("pass"), timeout=timeout))
                start.assert_not_called()


def encoded(value):
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


def head_stat(name="settings.json", size=2, **changes):
    value = {"name": name, "size": size, "mode": 0o600,
             "mtime": "2026-11-20T07:00:00.123456789Z", "linkTarget": ""}
    value.update(changes)
    return encoded({"status": 200,
                    "stat_base64": base64.b64encode(encoded(value)).decode("ascii")})


class HeadEnvelopeTests(ErrorAssertions, unittest.TestCase):
    def read(self, raw):
        return admission.decode_head(raw, "settings.json", max_file_bytes=4096)

    def test_regular_file_stat_returns_only_size_mode_and_time(self):
        self.assertEqual(self.read(head_stat()), {
            "size": 2, "mode": 0o600, "mtime": "2026-11-20T07:00:00.123456789Z",
        })

    def test_only_unambiguous_404_is_an_absence_observation(self):
        self.assertIsNone(self.read(encoded({"status": 404, "stat_base64": None})))
        for status, stat_value in ((404, "e30="), (200, None), (403, None),
                                   (500, PRIVATE), (True, None), ("404", None)):
            with self.subTest(status=status):
                self.blocked(lambda: self.read(encoded({"status": status, "stat_base64": stat_value})))

    def test_envelope_rejects_private_errors_extra_keys_and_pipeline_arrays(self):
        for value in ({"error": PRIVATE}, {"status": 404, "stat_base64": None, "secret": PRIVATE},
                      [None, {"status": 404, "stat_base64": None}], None):
            self.blocked(lambda: self.read(encoded(value)))

    def test_noncanonical_base64_and_duplicate_json_keys_are_rejected(self):
        for value in ("%%%" + PRIVATE, "e30=\n", "e31=", "e30", "é", "A" * 16385):
            self.blocked(lambda: self.read(encoded({"status": 200, "stat_base64": value})))
        self.blocked(lambda: self.read(b'{"status":200,"status":404,"stat_base64":null}'))
        inner = b'{"name":"settings.json","name":"' + PRIVATE.encode() + b'"}'
        self.blocked(lambda: self.read(encoded({"status": 200, "stat_base64": base64.b64encode(inner).decode()})))

    def test_name_link_mode_and_size_cannot_authorize_nonregular_or_oversized_files(self):
        for change in ({"name": "../settings.json"}, {"name": PRIVATE},
                       {"linkTarget": PRIVATE}, {"mode": 1 << 31}, {"mode": 1 << 27},
                       {"mode": True}, {"mode": -1}, {"mode": 0o4755},
                       {"size": True}, {"size": -1}, {"size": 4097}):
            with self.subTest(change=next(iter(change))):
                self.blocked(lambda: self.read(head_stat(**change)))

    def test_malformed_or_unbounded_metadata_is_not_echoed(self):
        for raw in (b"{", b"\xff", PRIVATE.encode() * 10000,
                    head_stat(mtime=PRIVATE), head_stat(mtime=None),
                    head_stat(extra=PRIVATE)):
            self.blocked(lambda: self.read(raw))


class FakeDockerLedger:
    """An explicit read-only protocol fixture. Unknown commands fail the test.

    It never delegates to a process, Docker, PowerShell, a socket or an endpoint.
    Metadata models independent expected Docker JSON, not collector internals.
    """

    def __init__(self):
        self.events = []
        self.guard_number = 0
        self.head_counts = {}
        self.copy_counts = {}
        self.inventory_output_limits = []
        self.hook = None
        self.endpoint = "npipe:////./pipe/dockerDesktopLinuxEngine"
        self.daemon = "fixture-daemon-0000000000000001"
        self.server = {"Version": "29.9.3", "ApiVersion": "1.56", "Os": "linux"}
        self.stopped = {"Running": False, "Paused": False, "Restarting": False,
                        "Dead": False, "Status": "exited", "Pid": 0,
                        "StartedAt": "2026-11-19T12:00:00Z", "FinishedAt": "2026-11-19T12:01:00Z"}
        self.mount = {"Type": "volume", "Name": "mtech-qwen-agent-state", "Driver": "local",
                      "Source": "/var/lib/docker/volumes/mtech-qwen-agent-state/_data",
                      "Destination": "/home/openhands/.openhands", "RW": True}
        self.target_id = admission.PINNED_CONTAINER_ID
        self.containers = {self.target_id: {
            "Id": self.target_id, "Image": admission.PINNED_IMAGE_ID,
            "State": copy.deepcopy(self.stopped), "Mounts": [copy.deepcopy(self.mount)],
        }}
        self.config = {"Entrypoint": ["tini", "--", "/opt/agent-canvas/entrypoint.sh"],
                       "Cmd": None, "User": "openhands", "Env": [
                           "HOME=/home/openhands", "OH_PERSISTENCE_DIR=/home/openhands/.openhands",
                           "AUTOMATION_DB_URL=sqlite+aiosqlite:////home/openhands/.openhands/automation/automations.db",
                           "CONFIG_AUTOMATION_DB=automation/automations.db", "PRIVATE_VALUE=" + PRIVATE,
                       ]}
        self.volume = {"Name": "mtech-qwen-agent-state", "Driver": "local", "Scope": "local", "Options": None}
        self.sources = {"/opt/agent-canvas/entrypoint.sh": b"# synthetic public entrypoint\n",
                        "/opt/agent-canvas/defaults.env": b"SYNTHETIC_ONLY=true\n"}
        self.contents = {**self.sources,
                         "/home/openhands/.openhands/settings.json": encoded({"api_key": PRIVATE})}
        self.alternate = {}
        self.contract = {
            "schema_version": 1, "id": "synthetic-offline-fixture-v1", "image_id": admission.PINNED_IMAGE_ID,
            "files": [{"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                      for path, data in self.sources.items()],
            "projection_scope": ["settings", "automation"],
            "coverage": {"settings": "conditional_schema_projection",
                         "automation": "conditional_selected_table_projection", "active_agent_binary": "UNQUALIFIED"},
        }

    def add_peer(self, *, running=False, shared=False, readonly=False):
        cid = "a" * 64
        status = copy.deepcopy(self.stopped)
        if running:
            status.update(Running=True, Status="running", Pid=123)
        mount = copy.deepcopy(self.mount) if shared else {
            "Type": "bind", "Source": "/unrelated/fixture", "Destination": "/work", "RW": True,
        }
        mount["RW"] = not readonly
        self.containers[cid] = {"Id": cid, "Image": "sha256:" + "b" * 64,
                                "State": status, "Mounts": [mount]}
        return self.containers[cid]

    def catalog_size(self, total):
        for number in range(1, total):
            identifier = f"{number:064x}"
            self.containers[identifier] = {
                "Id": identifier, "Image": "sha256:" + "b" * 64,
                "State": copy.deepcopy(self.stopped), "Mounts": [],
            }

    def __call__(self, argv, *, timeout_seconds, max_stdout_bytes, max_stderr_bytes):
        if not (0 < timeout_seconds <= 10 and 0 < max_stdout_bytes <= 64 * 1024 * 1024
                and max_stderr_bytes == 8192):
            raise AssertionError("Collector omitted or exceeded a fixed subprocess bound")
        argv = tuple(argv)
        self.events.append(argv)
        if self.hook:
            replacement = self.hook(self, argv)
            if replacement is not None:
                return replacement
        if argv[:3] == ("docker", "--context", "desktop-linux"):
            args = argv[3:]
            if args == ("context", "inspect", "desktop-linux", "--format", "{{json .Endpoints.docker.Host}}"):
                self.guard_number += 1
                return encoded(self.endpoint)
            if args == ("info", "--format", "{{json .ID}}"):
                return encoded(self.daemon)
            if args == ("version", "--format", "{{json .Server}}"):
                return encoded(self.server)
            if args == ("container", "ls", "--all", "--quiet", "--no-trunc"):
                self.inventory_output_limits.append(max_stdout_bytes)
                output = ("\n".join(reversed(self.containers)) + "\n").encode()
                if len(output) > max_stdout_bytes:
                    raise admission.AdmissionError("PROCESS_OUTPUT_LIMIT")
                return output
            if args[:3] == ("container", "inspect", "--format"):
                if args[3] == admission.INSPECT_FORMAT and all(cid in self.containers for cid in args[4:]):
                    return b"\n".join(encoded(self.containers[cid]) for cid in args[4:]) + b"\n"
                if args[3:] == (admission.TARGET_CONFIG_FORMAT, self.target_id):
                    return encoded(self.config)
            if args == ("volume", "inspect", "--format", admission.VOLUME_FORMAT, "mtech-qwen-agent-state"):
                return encoded(self.volume)
            if args[:2] == ("container", "cp") and len(args) == 4 and args[3] == "-":
                prefix = self.target_id + ":"
                if args[2].startswith(prefix):
                    path = args[2][len(prefix):]
                    if path in self.contents:
                        count = self.copy_counts.get(path, 0)
                        self.copy_counts[path] = count + 1
                        payload = self.alternate[path] if count and path in self.alternate else self.contents[path]
                        return archive((path.rsplit("/", 1)[1], payload))
        expected_prefix = ("pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(admission.HEAD_HELPER),
                           "-ContainerId", self.target_id, "-Path")
        if argv[:9] == expected_prefix and len(argv) == 12 and argv[10:] == ("-TimeoutSeconds", "8"):
            path = argv[9]
            if path not in set(self.sources) | set(admission.STATE_PATHS.values()):
                raise AssertionError("Unexpected archive path")
            count = self.head_counts.get(path, 0)
            self.head_counts[path] = count + 1
            if path not in self.contents:
                return encoded({"status": 404, "stat_base64": None})
            payload = self.alternate[path] if count >= 2 and path in self.alternate else self.contents[path]
            return head_stat(path.rsplit("/", 1)[1], len(payload))
        raise AssertionError("Unexpected external command; fixture refuses live fallback")


class CollectorLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="capture-ledger-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ledger = FakeDockerLedger()
        self.counter = 0

    def collect(self, *, expect_complete=False):
        self.counter += 1
        output = self.root / (PRIVATE + str(self.counter))
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(admission, "_read_contract", return_value=self.ledger.contract), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("Live fallback forbidden")), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            report = admission.collect_snapshot(output, runner=self.ledger)
        public = json.dumps(report) + stdout.getvalue() + stderr.getvalue()
        self.assertNotIn(PRIVATE, public)
        self.assertNotIn(str(output), public)
        self.assertNotIn(self.ledger.target_id, public)
        self.assertNotIn("Traceback", public)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertEqual(report["admission"], "BLOCKED")
        self.assertEqual(report["capture_complete"], expect_complete)
        self.assertEqual(report["snapshot_written"], expect_complete)
        self.assertEqual(output.exists(), expect_complete)
        if expect_complete:
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["projection"]["admission"], "BLOCKED")
            self.assertEqual(report["projection"]["components"]["accounting"]["status"], "unknown")
        else:
            self.assertTrue(report["errors"])
            self.assertIsNone(report["projection"])
        return report, output

    def assert_no_file_reads(self):
        self.assertFalse(any(event[0] == "pwsh" or event[3:5] == ("container", "cp")
                             for event in self.ledger.events))

    def test_complete_two_round_capture_preserves_private_bytes_without_admitting_startup(self):
        report, output = self.collect(expect_complete=True)
        self.assertEqual(self.ledger.guard_number, 4)
        self.assertEqual(report["inventory_count"], 1)
        self.assertEqual(report["shared_state_containers"], 1)
        self.assertEqual((output / "settings.json").read_bytes(), self.ledger.contents[admission.STATE_PATHS["settings.json"]])
        capture = json.loads((output / "capture.json").read_bytes())
        self.assertEqual(capture["files"]["automations.db-wal"], {"state": "absent"})
        self.assertEqual(self.ledger.copy_counts[admission.STATE_PATHS["settings.json"]], 2)
        for path in self.ledger.sources:
            self.assertEqual(self.ledger.copy_counts[path], 2)

    def test_unrelated_running_container_is_not_inspected_for_environment(self):
        self.ledger.add_peer(running=True)
        report, _ = self.collect(expect_complete=True)
        self.assertEqual(report["inventory_count"], 2)
        self.assertEqual(report["shared_state_containers"], 1)
        self.assertNotIn("Env", admission.INSPECT_FORMAT)
        config_calls = [event for event in self.ledger.events if admission.TARGET_CONFIG_FORMAT in event]
        self.assertEqual(len(config_calls), 4)
        self.assertTrue(all(event[-1] == self.ledger.target_id for event in config_calls))

    def test_256_container_inventory_is_fully_rechecked_in_all_four_guards(self):
        self.ledger.catalog_size(256)
        report, _ = self.collect(expect_complete=True)
        self.assertEqual(report["inventory_count"], 256)
        self.assertEqual(self.ledger.guard_number, 4)
        self.assertEqual(self.ledger.inventory_output_limits, [32768] * 4)
        observed = {}
        for event in self.ledger.events:
            if len(event) > 6 and event[6] == admission.INSPECT_FORMAT:
                self.assertLessEqual(len(event[7:]), 16)
                for identifier in event[7:]:
                    observed[identifier] = observed.get(identifier, 0) + 1
        self.assertEqual(observed, {identifier: 4 for identifier in self.ledger.containers})

    def test_257_container_inventory_is_rejected_before_source_or_private_reads(self):
        self.ledger.catalog_size(257)
        report, _ = self.collect()
        self.assertEqual(report["errors"], ["CONTAINER_INVENTORY_INVALID"])
        self.assertEqual(self.ledger.guard_number, 1)
        self.assertEqual(self.ledger.inventory_output_limits, [32768])
        self.assert_no_file_reads()

    def test_running_paused_restarting_dead_or_unknown_target_blocks_before_copy(self):
        for change in ({"Running": True}, {"Paused": True}, {"Restarting": True}, {"Dead": True},
                       {"Pid": 42}, {"Status": "unknown"}, {"Running": 0}, {"Pid": True}):
            with self.subTest(change=change):
                self.ledger = FakeDockerLedger()
                self.ledger.containers[self.ledger.target_id]["State"].update(change)
                self.collect()
                self.assert_no_file_reads()

    def test_other_live_users_of_named_or_overlapping_state_mount_block_even_readonly(self):
        for kind in ("named", "readonly", "ancestor-bind", "descendant-bind"):
            with self.subTest(kind=kind):
                self.ledger = FakeDockerLedger()
                peer = self.ledger.add_peer(running=True, shared=True, readonly=kind == "readonly")
                if kind.endswith("bind"):
                    mount = peer["Mounts"][0]
                    mount.update(Type="bind", Source="/var/lib/docker/volumes" if kind.startswith("ancestor")
                                 else self.ledger.mount["Source"] + "/automation")
                    mount.pop("Name")
                self.collect()
                self.assert_no_file_reads()

    def test_stopped_shared_container_is_included_in_all_stability_checks(self):
        self.ledger.add_peer(shared=True)
        report, _ = self.collect(expect_complete=True)
        self.assertEqual(report["shared_state_containers"], 2)

    def test_wrong_pinned_identity_endpoint_server_or_volume_blocks_before_copy(self):
        for field in ("image", "entrypoint", "cmd", "user", "endpoint", "api", "engine", "volume"):
            with self.subTest(field=field):
                self.ledger = FakeDockerLedger()
                if field == "image": self.ledger.containers[self.ledger.target_id]["Image"] = "sha256:" + "0" * 64
                elif field == "entrypoint": self.ledger.config["Entrypoint"] = [PRIVATE]
                elif field == "cmd": self.ledger.config["Cmd"] = [PRIVATE]
                elif field == "user": self.ledger.config["User"] = "root"
                elif field == "endpoint": self.ledger.endpoint = "tcp://" + PRIVATE
                elif field == "api": self.ledger.server["ApiVersion"] = "1.55"
                elif field == "engine": self.ledger.server["Version"] = "29.9.4"
                else: self.ledger.volume["Options"] = {"device": PRIVATE}
                self.collect()
                self.assert_no_file_reads()

    def test_state_shadow_mount_wrong_target_and_duplicate_volume_are_rejected(self):
        for kind in ("shadow", "wrong-destination", "duplicate", "wrong-driver"):
            with self.subTest(kind=kind):
                self.ledger = FakeDockerLedger()
                mounts = self.ledger.containers[self.ledger.target_id]["Mounts"]
                if kind == "shadow": mounts.append({"Type": "bind", "Source": "/elsewhere", "Destination": "/home/openhands/.openhands/automation", "RW": True})
                elif kind == "duplicate": mounts.append(copy.deepcopy(mounts[0]))
                elif kind == "wrong-destination": mounts[0]["Destination"] += "-wrong"
                else: mounts[0]["Driver"] = "remote"
                self.collect()
                self.assert_no_file_reads()

    def test_path_overrides_and_duplicate_env_are_blocked_without_exposing_values(self):
        for key in ("HOME", "OH_PERSISTENCE_DIR", "AUTOMATION_DB_URL", "CONFIG_AUTOMATION_DB", "OH_SETTINGS_PATH", "PYTHONPATH"):
            with self.subTest(key=key):
                self.ledger = FakeDockerLedger()
                self.ledger.config["Env"] = [entry for entry in self.ledger.config["Env"] if not entry.startswith(key + "=")]
                self.ledger.config["Env"].append(key + "=" + PRIVATE)
                self.collect()
                self.assert_no_file_reads()
        self.ledger = FakeDockerLedger()
        self.ledger.config["Env"].append("HOME=/home/openhands")
        self.collect()
        self.assert_no_file_reads()

    def test_native_failures_and_malformed_inventory_do_not_become_absence(self):
        for kind in ("failed-list", "duplicate-id", "missing-target", "missing-inspect", "malformed-inspect"):
            with self.subTest(kind=kind):
                self.ledger = FakeDockerLedger()
                def hook(ledger, argv):
                    if argv[3:5] == ("container", "ls"):
                        if kind == "failed-list": raise admission.AdmissionError("PROCESS_EXIT_FAILED")
                        if kind == "duplicate-id": return ((ledger.target_id + "\n") * 2).encode()
                        if kind == "missing-target": return ("a" * 64 + "\n").encode()
                    if len(argv) > 6 and argv[6] == admission.INSPECT_FORMAT:
                        if kind == "missing-inspect": return b""
                        if kind == "malformed-inspect": return b'{"private":"' + PRIVATE.encode()
                self.ledger.hook = hook
                self.collect()
                self.assert_no_file_reads()

    def test_identity_or_shared_writer_changes_at_later_guard_prevent_snapshot(self):
        for kind in ("daemon", "inventory", "target-start", "environment"):
            with self.subTest(kind=kind):
                self.ledger = FakeDockerLedger()
                def hook(ledger, argv):
                    if ledger.guard_number == 2 and argv[3:5] == ("context", "inspect"):
                        if kind == "daemon": ledger.daemon = "fixture-daemon-0000000000000002"
                        elif kind == "inventory": ledger.add_peer()
                        elif kind == "environment": ledger.config["Env"].append("SOMETHING_NEW=" + PRIVATE)
                        else: ledger.containers[ledger.target_id]["State"].update(Running=True, Status="running", Pid=99)
                self.ledger.hook = hook
                self.collect()

    def test_between_round_content_changes_are_detected_even_when_metadata_and_size_match(self):
        path = admission.STATE_PATHS["settings.json"]
        self.ledger.alternate[path] = self.ledger.contents[path].replace(b"7d18", b"9b24")
        report, _ = self.collect()
        self.assertEqual(report["errors"], ["CAPTURE_CONTENT_CHANGED"])

    def test_copy_failure_unsafe_archive_or_changed_stat_prevents_private_snapshot(self):
        for kind in ("cp-failed", "unsafe-member", "changed-stat", "contradictory-404"):
            with self.subTest(kind=kind):
                self.ledger = FakeDockerLedger()
                path = admission.STATE_PATHS["settings.json"]
                def hook(ledger, argv):
                    if argv[3:5] == ("container", "cp") and argv[-2] == ledger.target_id + ":" + path:
                        if kind == "cp-failed": raise admission.AdmissionError("PROCESS_EXIT_FAILED")
                        if kind == "unsafe-member": return archive(("../settings.json", b"{}"))
                    if argv[0] == "pwsh" and argv[9] == path:
                        if kind == "contradictory-404": return encoded({"status": 404, "stat_base64": "e30="})
                        if kind == "changed-stat" and ledger.head_counts.get(path) == 1:
                            return head_stat(size=len(ledger.contents[path]), mtime="2026-11-20T07:00:01Z")
                self.ledger.hook = hook
                self.collect()

    def test_source_mismatch_or_disappearance_stops_before_any_private_copy(self):
        for kind in ("different", "missing"):
            with self.subTest(kind=kind):
                self.ledger = FakeDockerLedger()
                path = "/opt/agent-canvas/entrypoint.sh"
                if kind == "different": self.ledger.contents[path] = PRIVATE.encode()
                else: del self.ledger.contents[path]
                self.collect()
                self.assertFalse(any(event[0] == "pwsh" and event[9] in admission.STATE_PATHS.values()
                                     for event in self.ledger.events))

    def test_existing_destination_never_runs_an_external_command(self):
        occupied = self.root / "occupied"
        occupied.mkdir()
        (occupied / "sentinel").write_text(PRIVATE)
        with mock.patch.object(admission, "_read_contract", return_value=self.ledger.contract):
            report = admission.collect_snapshot(occupied, runner=self.ledger)
        self.assertEqual(report["errors"], ["OUTPUT_ALREADY_EXISTS"])
        self.assertEqual(self.ledger.events, [])
        self.assertEqual((occupied / "sentinel").read_text(), PRIVATE)

    def test_symlink_destination_never_runs_an_external_command(self):
        occupied = self.root / "occupied"
        occupied.mkdir()
        link = self.root / "linked-parent"
        try:
            link.symlink_to(occupied, target_is_directory=True)
        except OSError as error:
            self.skipTest("OS disallows fixture symlink creation: " + error.__class__.__name__)
        with mock.patch.object(admission, "_read_contract", return_value=self.ledger.contract):
            report = admission.collect_snapshot(link / "new", runner=self.ledger)
        self.assertEqual(report["errors"], ["UNSAFE_OUTPUT_DIRECTORY"])
        self.assertEqual(self.ledger.events, [])
        self.assertFalse((occupied / "new").exists())

    def test_total_budget_exhaustion_never_launches_a_later_command(self):
        started = admission.time.monotonic()
        with mock.patch.object(admission.time, "monotonic", side_effect=[started, started + 2]), \
                mock.patch.object(admission, "_read_contract", return_value=self.ledger.contract):
            report = admission.collect_snapshot(self.root / "budget", timeout_seconds=1, runner=self.ledger)
        self.assertEqual(report["errors"], ["CAPTURE_TIME_BUDGET_EXHAUSTED"])
        self.assertEqual(self.ledger.events, [])
        self.assertFalse((self.root / "budget").exists())


class SourcePinTests(ErrorAssertions, unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="source-pin-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.helper = self.root / "helper.ps1"
        self.helper.write_bytes(b"# never executed fixture helper\n")
        self.path = self.root / "contract.json"
        self.contract = FakeDockerLedger().contract
        self.path.write_bytes(encoded(self.contract))
        fingerprint = hashlib.sha256(json.dumps(self.contract, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()
        for target, name, value in (
            (admission, "HEAD_HELPER", self.helper),
            (admission, "HEAD_HELPER_SHA256", hashlib.sha256(self.helper.read_bytes()).hexdigest()),
            (admission, "SOURCE_CONTRACT", self.path),
            (admission.state, "SUPPORTED_CONTRACT_ID", self.contract["id"]),
            (admission.state, "SUPPORTED_CONTRACT_SHA256", fingerprint),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_exact_contract_and_helper_are_required_but_whitespace_is_not_identity(self):
        self.assertEqual(admission._read_contract(), self.contract)
        self.path.write_text(json.dumps(self.contract, indent=4), encoding="utf-8")
        self.assertEqual(admission._read_contract(), self.contract)
        self.helper.write_bytes(b"# changed helper " + PRIVATE.encode())
        self.blocked(admission._read_contract)

    def test_mutated_source_contract_cannot_authorize_a_new_path_or_image(self):
        for field in ("path", "hash", "image"):
            changed = copy.deepcopy(self.contract)
            if field == "path": changed["files"][0]["path"] = "/usr/local/" + PRIVATE
            elif field == "hash": changed["files"][0]["sha256"] = "0" * 64
            else: changed["image_id"] = "sha256:" + "f" * 64
            self.path.write_bytes(encoded(changed))
            self.blocked(admission._read_contract)

    def test_helper_pin_allows_only_crlf_to_lf_equivalence_without_executing_it(self):
        original = self.helper.read_bytes()
        with mock.patch("subprocess.Popen", side_effect=AssertionError("Pin checks must not execute a helper")):
            self.helper.write_bytes(original.replace(b"\n", b"\r\n"))
            self.assertEqual(admission._read_contract(), self.contract)
            for changed in (original.replace(b"\n", b"\r"), original.replace(b"fixture", b"modified")):
                self.helper.write_bytes(changed)
                self.blocked(admission._read_contract)

    def test_unset_helper_pin_blocks_before_the_command_ledger(self):
        ledger = FakeDockerLedger()
        with mock.patch.object(admission, "HEAD_HELPER_SHA256", None):
            report = admission.collect_snapshot(self.root / "new", runner=ledger)
        self.assertEqual(report["errors"], ["HEAD_HELPER_UNQUALIFIED"])
        self.assertEqual(ledger.events, [])


if __name__ == "__main__":
    unittest.main()
