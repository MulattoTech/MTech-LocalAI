"""Native HTTP transport checks against an ephemeral loopback fixture only.

Run directly for a JSON receipt. Exit 77 means pwsh is unavailable and native
transport was NOT qualified. unittest discovery reports six explicit skips in
that environment. No Start/Verify, Docker, model, or real service is invoked.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import socketserver
import subprocess
import tempfile
import threading
import time
import unittest


PWSH = shutil.which("pwsh")
MODULE = Path(__file__).resolve().parents[1] / "PromptStudio.Common.psm1"
APPROVED_MODULE = "a695a288b63afb643ed68fb3bafc74dd78a2c8c532f4d613578e1621c4dad2a0"
BODY = b'{"status":"ready"}'
BODY_HASH = hashlib.sha256(BODY).hexdigest()
DRIVER = r"""#requires -Version 7.0
param([string]$FixtureBase, [int]$TimeoutMilliseconds)
$ErrorActionPreference = 'Stop'
$WarningPreference = 'SilentlyContinue'
$uri = [uri]$FixtureBase
if ($uri.Scheme -cne 'http' -or $uri.Host -cne '127.0.0.1' -or
    $uri.Port -in @(1234, 18330, 18331) -or $uri.AbsolutePath -cne '/') {
    throw 'Only the ephemeral loopback fixture is permitted.'
}
$modulePath = Join-Path $PSScriptRoot 'PromptStudio.Common.psm1'
$utf8 = [System.Text.UTF8Encoding]::new($false, $true)
$canonical = $utf8.GetBytes($utf8.GetString([IO.File]::ReadAllBytes($modulePath)).Replace("`r`n", "`n"))
$sha = [Security.Cryptography.SHA256]::Create()
try { $hash = ([BitConverter]::ToString($sha.ComputeHash($canonical))).Replace('-', '').ToLowerInvariant() }
finally { $sha.Dispose() }
if ($hash -cne 'a695a288b63afb643ed68fb3bafc74dd78a2c8c532f4d613578e1621c4dad2a0') {
    throw 'Unreviewed native transport module; execution refused.'
}
$module = Import-Module $modulePath -PassThru -DisableNameChecking -ErrorAction Stop
$warm = & $module { param($u) Invoke-PromptStudioHttpTransport -Uri $u -TimeoutMilliseconds 2000 } ($FixtureBase + 'warmup')
if ($warm.StatusCode -ne 200 -or $warm.Content -cne '{"status":"ready"}') {
    throw 'Native fixture warmup did not succeed.'
}
$watch = [Diagnostics.Stopwatch]::StartNew()
$result = & $module {
    param($u, $t)
    Invoke-PromptStudioHttpTransport -Uri $u -TimeoutMilliseconds $t
} ($FixtureBase + 'fixture') $TimeoutMilliseconds
$watch.Stop()
$sha = [Security.Cryptography.SHA256]::Create()
try { $bodyHash = ([BitConverter]::ToString($sha.ComputeHash($utf8.GetBytes($result.Content)))).Replace('-', '').ToLowerInvariant() }
finally { $sha.Dispose() }
[pscustomobject]@{
    status = $result.StatusCode; content_type = $result.ContentType
    body_length = $result.Content.Length; body_sha256 = $bodyHash
    elapsed_ms = $watch.Elapsed.TotalMilliseconds
} | ConvertTo-Json -Compress
"""


class FixtureServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, mode):
        self.mode = mode
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.requests = []
        self.workers = []
        self.errors = []
        super().__init__(("127.0.0.1", 0), FixtureHandler)

    def handle_error(self, request, client_address):
        with self.lock:
            self.errors.append("Unexpected fixture handler failure")

    def process_request(self, request, client_address):
        worker = threading.Thread(target=self.process_request_thread,
                                  args=(request, client_address), daemon=True)
        with self.lock:
            self.workers.append(worker)
        worker.start()


class FixtureHandler(socketserver.StreamRequestHandler):
    def setup(self):
        self.request.settimeout(0.25)
        super().setup()

    def send(self, data):
        self.wfile.write(data)
        self.wfile.flush()

    def handle(self):
        try:
            request = self.rfile.readline(8192).decode("ascii").split()
            if len(request) != 3 or request[0] != "GET":
                return
            for _ in range(32):
                line = self.rfile.readline(8192)
                if line in (b"\r\n", b"\n", b""):
                    break
            path = request[1]
            with self.server.lock:
                self.server.requests.append(path)
            if path in ("/warmup", "/redirect-target"):
                self.success()
                return
            if path != "/fixture":
                raise AssertionError("Unexpected fixture path")
            mode = self.server.mode
            if mode == "success":
                self.success()
            elif mode == "redirect":
                self.send(b"HTTP/1.1 302 Found\r\nLocation: /redirect-target\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            elif mode == "large_body":
                self.send(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 65537\r\nConnection: close\r\n\r\n" + b"x" * 65537)
            elif mode == "large_headers":
                self.send(b"HTTP/1.1 200 OK\r\nX-Fixture: " + b"x" * 17000 + b"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            elif mode == "trickle_headers":
                self.send(b"HTTP/1.1 200 OK\r\nX-Fixture: ")
                if self.trickle(40):
                    self.send(b"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            elif mode == "trickle_body":
                self.send(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 40\r\nConnection: close\r\n\r\n")
                self.trickle(40)
            else:
                raise AssertionError("Unknown fixture mode")
        except (ConnectionError, TimeoutError):
            # Expected when the real transport enforces its timeout or limits.
            pass

    def success(self):
        self.send(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " +
                  str(len(BODY)).encode("ascii") + b"\r\nConnection: close\r\n\r\n" + BODY)

    def trickle(self, count):
        for _ in range(count):
            if self.server.stop_event.wait(0.03):
                return False
            self.send(b"x")
        return True


@contextmanager
def local_fixture(mode):
    server = FixtureServer(mode)
    if server.server_address[1] in (1234, 18330, 18331):
        server.server_close()
        raise AssertionError("Ephemeral fixture selected a reserved service port")
    thread = threading.Thread(target=server.serve_forever,
                              kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.stop_event.set()
        server.shutdown()
        server.server_close()
        deadline = time.monotonic() + 1
        for worker in [thread, *server.workers]:
            worker.join(max(0, deadline - time.monotonic()))
        if any(worker.is_alive() for worker in [thread, *server.workers]):
            raise AssertionError("Fixture thread cleanup exceeded its one-second budget")


@unittest.skipUnless(PWSH, "PowerShell 7 unavailable: native HTTP transport NOT qualified")
class NativePromptStudioHttpTests(unittest.TestCase):
    receipts = []
    module_raw_sha256 = None

    @classmethod
    def setUpClass(cls):
        cls.receipts = []
        source = MODULE.read_bytes()
        canonical = source.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
        if hashlib.sha256(canonical).hexdigest() != APPROVED_MODULE:
            raise AssertionError("Unreviewed native transport module; execution refused")
        cls.module_raw_sha256 = hashlib.sha256(source).hexdigest()
        temporary = tempfile.TemporaryDirectory(prefix="satelligence-http-fixture-")
        cls.addClassCleanup(temporary.cleanup)
        frozen = Path(temporary.name)
        (frozen / "PromptStudio.Common.psm1").write_bytes(source)
        cls.driver = frozen / "native_http_probe.ps1"
        cls.driver.write_text(DRIVER, encoding="utf-8")

    def probe(self, mode):
        receipt = {"case": mode, "process_exit": None, "elapsed_ms": None}
        self.receipts.append(receipt)
        with local_fixture(mode) as server:
            base = f"http://127.0.0.1:{server.server_address[1]}/"
            result = subprocess.run(
                [PWSH, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(self.driver),
                 "-FixtureBase", base, "-TimeoutMilliseconds", "200"],
                capture_output=True, text=True, encoding="utf-8", timeout=10)
            receipt["process_exit"] = result.returncode
            self.assertEqual(result.returncode, 0, result.stderr[-1000:])
            observed = json.loads(result.stdout)
            receipt.update(observed)
            receipt["requests"] = list(server.requests)
            self.assertEqual(server.errors, [])
            self.assertEqual(server.requests.count("/warmup"), 1)
            self.assertEqual(server.requests.count("/fixture"), 1)
            self.assertLessEqual(observed["elapsed_ms"], 1000)
            return observed, list(server.requests)

    def test_success(self):
        observed, _ = self.probe("success")
        self.assertEqual(observed["status"], 200)
        self.assertEqual(observed["content_type"], "application/json")
        self.assertEqual(observed["body_sha256"], BODY_HASH)

    def test_redirect_is_not_followed(self):
        observed, requests = self.probe("redirect")
        self.assertEqual(observed["status"], 302)
        self.assertNotIn("/redirect-target", requests)

    def assert_rejected(self, mode, deadline=False):
        observed, _ = self.probe(mode)
        self.assertEqual(observed["status"], 0)
        self.assertEqual(observed["body_length"], 0)
        if deadline:
            self.assertGreaterEqual(observed["elapsed_ms"], 100)

    def test_body_limit(self):
        self.assert_rejected("large_body")

    def test_header_limit(self):
        self.assert_rejected("large_headers")

    def test_trickled_headers_deadline(self):
        self.assert_rejected("trickle_headers", deadline=True)

    def test_trickled_body_deadline(self):
        self.assert_rejected("trickle_body", deadline=True)


if __name__ == "__main__":
    if not PWSH:
        print(json.dumps({"fixture": "satelligence-native-http", "qualified": False,
                          "skipped": "PowerShell 7 unavailable", "cases": []}))
        raise SystemExit(77)
    program = unittest.main(verbosity=2, exit=False)
    result = program.result
    qualified = result.wasSuccessful() and result.testsRun == 6 and not result.skipped
    print(json.dumps({"fixture": "satelligence-native-http", "qualified": qualified,
                      "module_raw_sha256": NativePromptStudioHttpTests.module_raw_sha256,
                      "module_canonical_sha256": APPROVED_MODULE,
                      "tests_run": result.testsRun, "failures": len(result.failures),
                      "errors": len(result.errors), "cases": NativePromptStudioHttpTests.receipts}, indent=2))
    raise SystemExit(0 if qualified else 1)
