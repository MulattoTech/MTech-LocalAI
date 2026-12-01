"""Independent CPU-only checks for the fixed offline pilot constructor.

These fixtures contain public policy values and synthetic canaries. They do not
read deployment state, create a pilot, or exercise a live model/runtime.
"""
import contextlib
import copy
import json
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import offline_pilot_builder as builder


PRIVATE = "pilot-builder-private-canary-782d"
REFERENCE_SHA256 = "acbd33ec409e5e3a8a1225c070215e81796fb28ed7003cd1d77696f9b4e824b0"
CORPUS = {
    "AGENTS.md": (5783, "90c21b15d0aaebb27003b6196d642eb6f40d30505c33abf28f8a193ed535f226"),
    "docs/OWNER_AUTHORIZATION.md": (4331, "dc9af35a0eb2cd4933721d9cc4b4a1aeeca2ba8bf71ec32381df95064c2e003a"),
    "README.md": (17123, "85828daafc970b269e0d8194fdd582115b79a780a6f83dcef3a771dcf13a81bd"),
    "docs/TESTING.md": (27167, "8213709309891922c45c595d8a1e98000fdbab35365f46ca2cffe31a0a04a40c"),
}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


@contextlib.contextmanager
def owned_directory():
    """Restore write bits only on our ordinary fixture files for Windows cleanup."""
    with tempfile.TemporaryDirectory(prefix="pilot-corpus-fixture-") as directory:
        base = Path(directory)
        try:
            yield base
        finally:
            for folder, _directories, files in os.walk(base, followlinks=False):
                for name in files:
                    path = Path(folder) / name
                    if not path.is_symlink() and path.is_file():
                        path.chmod(path.stat().st_mode | stat.S_IWUSR)


def corpus_fingerprints(root):
    return {name: (len((root / name).read_bytes()), hashlib.sha256((root / name).read_bytes()).hexdigest())
            for name in CORPUS}


class FixedCandidateTests(unittest.TestCase):
    def assert_refused(self, value):
        before = copy.deepcopy(value)
        with self.assertRaises(builder.PilotValidationError) as failure:
            builder.validate_candidate(value)
        self.assertNotIn(PRIVATE, str(failure.exception))
        self.assertLess(len(str(failure.exception)), 160)
        self.assertEqual(value, before)

    def test_fixed_candidate_is_deterministic_and_accepts_its_public_contract(self):
        first = builder.build_candidate()
        second = builder.build_candidate()
        self.assertIs(type(first), dict)
        self.assertIsNot(first, second)
        self.assertEqual(encoded(first), encoded(second))
        before = encoded(first)
        builder.validate_candidate(first)
        self.assertEqual(encoded(first), before)

    def test_returned_candidate_mutation_cannot_change_later_construction(self):
        expected = encoded(builder.build_candidate())
        changed = builder.build_candidate()
        changed.clear()
        changed[PRIVATE] = {"secret": PRIVATE}
        self.assertEqual(encoded(builder.build_candidate()), expected)

    def test_non_mapping_inputs_are_refused_without_private_error_values(self):
        for value in (None, [], PRIVATE, True, False, 0, 1, 1.0):
            with self.subTest(kind=type(value).__name__, boolean=value if type(value) is bool else None):
                self.assert_refused(value)

    def test_extra_root_fields_are_not_silently_dropped(self):
        candidate = builder.build_candidate()
        candidate[PRIVATE] = PRIVATE
        self.assert_refused(candidate)

    def test_missing_fixed_root_fields_are_not_filled_by_defaults(self):
        expected = builder.build_candidate()
        for key in expected:
            with self.subTest(field=key):
                candidate = copy.deepcopy(expected)
                del candidate[key]
                self.assert_refused(candidate)

    def test_mapping_order_does_not_change_the_fixed_candidate_meaning(self):
        candidate = builder.build_candidate()
        reordered = dict(reversed(list(candidate.items())))
        builder.validate_candidate(reordered)
        self.assertEqual(encoded(candidate), encoded(reordered))

    def test_candidate_keeps_reviewed_request_controls_explicit_and_nonexecuting(self):
        candidate = builder.build_candidate()
        self.assertEqual(candidate["purpose"], "offline_reference_function_fixture")
        self.assertEqual(candidate["admission"], "BLOCKED")
        for key in ("executable", "activation_released", "installed_factory_qualified"):
            self.assertIs(candidate[key], False, key)
        request = candidate["request"]
        expected = {
            "workspace": {"kind": "LocalWorkspace", "working_dir": "/projects/MTerm-CLI"},
            "worktree": False, "worktree_options": None,
            "parent_conversation_id": None,
            "confirmation_policy": {"kind": "AlwaysConfirm"},
            "security_analyzer": None, "initial_message": None,
            "max_iterations": 8, "stuck_detection": True,
            "secrets": {}, "secrets_encrypted": False,
            "tool_module_qualnames": {}, "client_tools": [],
            "agent_launch_additions": None, "agent_definitions": [],
            "plugins": [], "hook_config": None, "user_id": None,
            "observability_metadata": {}, "observability_tags": [],
            "observability_parent_span_context": None,
            "autotitle": False, "title_llm_profile": None, "prompt": None,
            "agent_profile_id": None, "agent": None,
            "max_budget_per_run": None, "conversation_runtime": "local", "container": None,
        }
        for key, value in expected.items():
            with self.subTest(field=key):
                self.assertIs(type(request[key]), type(value))
                self.assertEqual(request[key], value)
        identity = candidate["identity"]
        self.assertEqual(identity["kind"], "fixed_synthetic_fixture_never_submit")
        self.assertEqual(identity["conversation_id"], "00000000-0000-4000-8000-000000000001")
        self.assertEqual(request["conversation_id"], identity["conversation_id"])
        self.assertIs(identity["fresh_live_identity_required"], True)
        self.assertIsNone(identity["runtime_id"])
        self.assertIsNone(identity["model_instance_id"])
        self.assertIn("UNRESOLVED", identity["session_authentication"])

    def test_explicit_inline_llm_and_context_preserve_public_policy_without_saved_selectors(self):
        settings = builder.build_candidate()["request"]["agent_settings"]
        self.assertEqual(settings["schema_version"], 10)
        self.assertEqual(settings["agent_kind"], "openhands")
        self.assertEqual(settings["agent"], "CodeActAgent")
        self.assertEqual(settings["tools"], [{"name": "terminal", "params": {}}])
        self.assertEqual(settings["tool_concurrency_limit"], 1)
        self.assertIs(settings["enable_classify_and_switch_llm_tool"], False)
        self.assertEqual(settings["mcp_config"], {})
        self.assertEqual(settings["meta_profile_llms"], {})
        self.assertIsNone(settings["meta_profile"])
        self.assertIsNone(settings["active_meta_profile"])
        self.assertIsNone(settings["persona"])
        self.assertEqual(settings["condenser"], {"condenser_kind": "no_op", "enabled": False})
        self.assertIs(settings["verification"]["critic_enabled"], False)
        self.assertIs(settings["verification"]["enable_iterative_refinement"], False)
        self.assertIsNone(settings["verification"]["critic_api_key"])
        for forbidden in ("mcp_server_refs", "secret_refs", "integration_refs", "public_skills", "revision", "id"):
            self.assertNotIn(forbidden, settings)
        llm = settings["llm"]
        expected = {
            "model": "openai/mtech-local", "base_url": "http://host.docker.internal:1234/v1",
            "api_mode": "chat", "auth_type": "api_key", "provider_connection_id": None,
            "subscription_vendor": None, "num_retries": 0, "timeout": 180,
            "max_input_tokens": 24576, "max_output_tokens": 4096, "max_message_chars": 8000,
            "stream": False, "caching_prompt": False, "native_tool_calling": True,
            "extra_headers": {}, "litellm_extra_body": {}, "fallback_strategy": None,
            "log_completions": False, "retry_listener": None,
        }
        for key, value in expected.items():
            with self.subTest(field=key):
                self.assertIs(type(llm[key]), type(value))
                self.assertEqual(llm[key], value)
        # The pinned LLM model exposes a computed subscription flag. Passing
        # that output back through its compatibility hook can change auth.
        self.assertNotIn("is_subscription", llm)
        self.assertNotIn("schema_version", llm)
        context = settings["agent_context"]
        for key in ("load_user_skills", "load_public_skills", "load_project_skills", "load_memory"):
            self.assertIs(context[key], False, key)
        for key in ("skills", "registered_marketplaces", "disabled_skills"):
            self.assertEqual(context[key], [])
        self.assertEqual(context["secrets"], {})
        for key in ("system_message_suffix", "user_message_suffix", "memory_context", "current_datetime"):
            self.assertIsNone(context[key])

    def test_manifest_separates_proposed_limits_from_runtime_enforcement(self):
        candidate = builder.build_candidate()
        resources = candidate["resources"]
        self.assertEqual((resources["cpus"], resources["memory_bytes"], resources["pids"]),
                         (2, 4294967296, 256))
        self.assertIs(resources["platform_enforcement_qualified"], False)
        budgets = candidate["budgets"]
        expected = {"attempts": 1, "conversations": 1, "inference_slots": 1,
                    "maximum_cumulative_agent_iterations": 8,
                    "maximum_total_inference_requests": 10,
                    "maximum_external_read_approvals": 4,
                    "maximum_total_tool_or_control_approvals": 6,
                    "maximum_output_tokens_per_request": 4096,
                    "maximum_active_seconds": 900, "cleanup_reserve_seconds": 300}
        for key, value in expected.items():
            self.assertIs(type(budgets[key]), int)
            self.assertEqual(budgets[key], value)
        self.assertIs(budgets["enforcement_qualified"], False)
        self.assertIs(budgets["automatic_retry"], False)
        self.assertIsNone(budgets["aggregate_generated_token_ceiling"])
        corpus = candidate["corpus"]
        self.assertEqual({r["path"]: (r["bytes"], r["sha256"]) for r in corpus["files"]}, CORPUS)
        self.assertEqual(corpus["total_file_bytes"], 54404)
        self.assertIs(corpus["original_checkout_mounted"], False)
        self.assertIs(corpus["model_task_submitted"], False)
        self.assertIs(candidate["provenance"]["installed_source_binding_verified"], False)
        self.assertRegex(candidate["provenance"]["reference_bundle_sha256"], r"\A[0-9a-f]{64}\Z")

    def test_policy_drift_and_type_coercions_are_refused(self):
        cases = [
            (("request", "agent_profile_id"), PRIVATE),
            (("request", "initial_message"), {"role": "user", "content": PRIVATE}),
            (("request", "confirmation_policy", "kind"), "NeverConfirm"),
            (("request", "autotitle"), True),
            (("request", "plugins"), [{"source": PRIVATE}]),
            (("request", "hook_config"), {"hooks": PRIVATE}),
            (("request", "tool_module_qualnames"), {"tool": PRIVATE}),
            (("request", "client_tools"), [PRIVATE]),
            (("request", "agent_definitions"), [PRIVATE]),
            (("request", "worktree"), True),
            (("request", "max_iterations"), True),
            (("request", "agent_settings", "tools", 0, "params"), None),
            (("request", "agent_settings", "llm", "num_retries"), False),
            (("request", "agent_settings", "llm", "timeout"), 180.0),
            (("request", "agent_settings", "llm", "base_url"), "https://example.invalid/"),
            (("request", "agent_settings", "agent_context", "load_memory"), True),
            (("environment", "HOME"), PRIVATE),
            (("server_settings", "load_memory"), True),
            (("resources", "docker_socket"), True),
            (("identity", "conversation_id"), "00000000-0000-4000-8000-000000000002"),
        ]
        for path, value in cases:
            with self.subTest(path=path):
                candidate = builder.build_candidate()
                current = candidate
                for key in path[:-1]:
                    current = current[key]
                current[path[-1]] = value
                self.assert_refused(candidate)

    def test_building_does_not_inherit_environment_or_read_a_state_file(self):
        expected = encoded(builder.build_candidate())
        with mock.patch.dict(os.environ, {"HOME": PRIVATE, "OH_PERSISTENCE_DIR": PRIVATE,
                                          "HTTPS_PROXY": PRIVATE, "PYTHONPATH": PRIVATE,
                                          "OPENAI_API_KEY": PRIVATE}, clear=False), \
                mock.patch.object(builder, "_read_pinned", side_effect=AssertionError("Unexpected read")):
            self.assertEqual(encoded(builder.build_candidate()), expected)

    def test_candidate_uses_pinned_annotated_fields_without_claiming_sdk_validation(self):
        raw = Path(__file__).with_name("pilot-reference-functions.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REFERENCE_SHA256)
        bundle = json.loads(raw)
        fields = {item["id"]: item for item in bundle["field_manifests"]}
        request = builder.build_candidate()["request"]
        settings = request["agent_settings"]
        groups = (("request.StartConversationRequest", request),
                  ("settings.OpenHandsAgentSettings", settings),
                  ("llm.LLM", settings["llm"]),
                  ("context.AgentContext", settings["agent_context"]),
                  ("settings.NoOpCondenserSettings", settings["condenser"]),
                  ("settings.VerificationSettings", settings["verification"]))
        for name, value in groups:
            with self.subTest(reference=name):
                self.assertEqual(set(value), set(fields[name]["effective_annotated_input_field_names"]))
                self.assertIs(fields[name]["schema_validation_executed"], False)
        self.assertIs(bundle["full_sdk_validation_qualified"], False)
        self.assertIs(bundle["installed_sdk_imported"], False)


class CorpusBoundaryTests(unittest.TestCase):
    def assert_refused(self, operation):
        with self.assertRaises(builder.PilotValidationError) as failure:
            operation()
        self.assertNotIn(PRIVATE, str(failure.exception))
        self.assertLess(len(str(failure.exception)), 160)

    def test_materialized_corpus_has_exact_public_bytes_and_readonly_file_bits(self):
        with owned_directory() as base:
            root = base / "corpus"
            root.mkdir()
            builder.materialize_corpus(root)
            self.assertEqual(corpus_fingerprints(root), CORPUS)
            self.assertEqual({path.relative_to(root).as_posix() for path in root.rglob("*")},
                             set(CORPUS) | {"docs"})
            self.assertEqual(sum(size for size, _sha in CORPUS.values()), 54404)
            for name in CORPUS:
                mode = (root / name).stat().st_mode
                self.assertEqual(mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH), 0)
            before = corpus_fingerprints(root)
            builder.validate_corpus(root)
            self.assertEqual(corpus_fingerprints(root), before)

    def test_missing_destination_is_not_created_implicitly(self):
        with owned_directory() as base:
            missing = base / PRIVATE
            self.assert_refused(lambda: builder.materialize_corpus(missing))
            self.assertFalse(missing.exists())

    def test_existing_nonempty_destination_is_preserved(self):
        with owned_directory() as base:
            sentinel = base / "existing.txt"
            sentinel.write_text(PRIVATE, encoding="utf-8")
            self.assert_refused(lambda: builder.materialize_corpus(base))
            self.assertEqual(sentinel.read_text(encoding="utf-8"), PRIVATE)
            self.assertEqual(list(base.iterdir()), [sentinel])

    def test_existing_materialized_corpus_is_not_overwritten(self):
        with owned_directory() as base:
            builder.materialize_corpus(base)
            before = corpus_fingerprints(base)
            self.assert_refused(lambda: builder.materialize_corpus(base))
            self.assertEqual(corpus_fingerprints(base), before)

    def test_content_drift_is_refused_without_repairing_the_fixture(self):
        with owned_directory() as base:
            builder.materialize_corpus(base)
            target = base / "README.md"
            original = target.read_bytes()
            altered = bytes([original[0] ^ 1]) + original[1:]
            target.chmod(0o644)
            target.write_bytes(altered)
            target.chmod(0o444)
            self.assert_refused(lambda: builder.validate_corpus(base))
            self.assertEqual(target.read_bytes(), altered)

    def test_extra_files_and_missing_members_are_refused(self):
        for change in ("extra", "missing"):
            with self.subTest(change=change), owned_directory() as base:
                builder.materialize_corpus(base)
                if change == "extra":
                    (base / "unreviewed.txt").write_text(PRIVATE, encoding="utf-8")
                else:
                    target = base / "docs/TESTING.md"
                    target.chmod(0o644)
                    target.unlink()
                self.assert_refused(lambda: builder.validate_corpus(base))

    def test_writable_file_is_refused_even_with_correct_bytes(self):
        with owned_directory() as base:
            builder.materialize_corpus(base)
            (base / "README.md").chmod(0o644)
            self.assertEqual(corpus_fingerprints(base), CORPUS)
            self.assert_refused(lambda: builder.validate_corpus(base))

    def test_enclosing_git_marker_is_refused(self):
        with owned_directory() as base:
            root = base / "corpus"
            root.mkdir()
            builder.materialize_corpus(root)
            (base / ".git").write_text(PRIVATE, encoding="utf-8")
            self.assert_refused(lambda: builder.validate_corpus(root))
            self.assertEqual(corpus_fingerprints(root), CORPUS)

    def test_hardlinked_corpus_member_is_refused_even_when_its_bytes_match(self):
        with owned_directory() as base:
            root = base / "corpus"
            root.mkdir()
            builder.materialize_corpus(root)
            member = root / "README.md"
            outside = base / "same-public-content.txt"
            outside.write_bytes(member.read_bytes())
            member.chmod(0o644)
            member.unlink()
            os.link(outside, member)
            member.chmod(0o444)
            before = outside.read_bytes()
            self.assertEqual(corpus_fingerprints(root), CORPUS)
            self.assert_refused(lambda: builder.validate_corpus(root))
            self.assertEqual(outside.read_bytes(), before)
    def test_symlink_root_and_member_are_refused_without_following_them(self):
        with owned_directory() as base:
            root = base / "corpus"
            root.mkdir()
            alias = base / "alias"
            try:
                alias.symlink_to(root, target_is_directory=True)
            except OSError as exc:
                self.skipTest("OS disallows the real symlink fixture: " + type(exc).__name__)
            self.assert_refused(lambda: builder.materialize_corpus(alias))
            self.assertEqual(list(root.iterdir()), [])
            builder.materialize_corpus(root)
            outside = base / "same-public-content.txt"
            member = root / "README.md"
            outside.write_bytes(member.read_bytes())
            member.chmod(0o644)
            member.unlink()
            member.symlink_to(outside)
            before = outside.read_bytes()
            self.assert_refused(lambda: builder.validate_corpus(root))
            self.assertEqual(outside.read_bytes(), before)


class BuilderCliPrivacyTests(unittest.TestCase):
    def test_rejected_apply_argument_does_not_echo_its_value(self):
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(Path(builder.__file__).resolve()), "--json", "--apply", PRIVATE],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=3,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(PRIVATE.encode(), result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
