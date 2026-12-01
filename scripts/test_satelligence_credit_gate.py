"""Synthetic-only credit gate tests. Never contacts a billing or inference API."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import hashlib
import hmac
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from satelligence_budget import BudgetDenied, USD
from satelligence_credit_gate import FixtureLedger, FixturePolicy, TextRequest, authorize_production

NOW = 1_800_000_000
KEY = bytes.fromhex("42" * 32)  # Public test fixture; not a production secret.
PRICE = 1000 * USD  # Arbitrary synthetic price; NOT real provider pricing.
SOURCE = hashlib.sha256(b"synthetic billing evidence").hexdigest()
POLICY = FixturePolicy("fixture-ledger", "fixture-grant", "fixture-org",
                       "fixture-project", "fixture-model", "/v1/responses", NOW + 3600)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def signed(kind, payload, key=KEY):
    mac = hmac.new(key, b"satelligence-fixture-v2:" + kind.encode("ascii") +
                   b"\0" + canonical(payload), hashlib.sha256).hexdigest()
    return {"kind": kind, "payload": payload, "mac": mac}


def quote(*, at=NOW, **overrides):
    value = dict(scope=POLICY.digest(), observed_at=at, remaining_micros=100*USD,
                 price_valid_until=NOW+1800, input_price=PRICE, output_price=PRICE,
                 verified=True, promotional_only=True, cash_blocked=True,
                 all_consumers_governed=True, eligible=True, source_sha256=SOURCE)
    value.update(overrides)
    return signed("credit", value)


def request(key="request-a", n=500, category="satelligence"):
    return TextRequest(key, category, hashlib.sha256(key.encode()).hexdigest(),
                       POLICY.model, POLICY.endpoint, n, n, 30)


def receipt(req, token, actual=USD, at=NOW, receipt_id="fixture-receipt-a", **overrides):
    value = dict(scope=POLICY.digest(), key=req.key, dispatch_token=token,
                 payload_sha256=req.payload_sha256, provider_receipt_id=receipt_id,
                 observed_at=at, actual_micros=actual,
                 outcome="billed" if actual else "not_billed", source_sha256=SOURCE)
    value.update(overrides)
    return signed("settlement", value)


def worker(mode, db, anchor, key):
    class InterruptAfterAnchor(FixtureLedger):
        def _commit_main(self, connection):
            os._exit(91)

    cls = InterruptAfterAnchor if mode == "anchor-crash" else FixtureLedger
    ledger = cls(Path(db), Path(anchor), POLICY, KEY, clock=lambda: NOW)
    try:
        if mode in ("claim", "claim-crash"):
            ledger.claim(request(key), quote())
            if mode == "claim-crash":
                os._exit(92)
            return 0
        ledger.reserve(request(key, 20000 if mode == "compete" else 500), quote())
    except BudgetDenied:
        return 20
    return 0


class CreditGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        (root / "independent").mkdir()
        self.db = root / "ledger.sqlite"
        self.anchor = root / "independent" / "anchor.sqlite"
        self.now = NOW
        self.ledger = FixtureLedger.enroll(self.db, self.anchor, POLICY, KEY,
                                           clock=lambda: self.now)

    def tearDown(self):
        self.temp.cleanup()

    def reopen(self):
        return FixtureLedger(self.db, self.anchor, POLICY, KEY, clock=lambda: self.now)

    def reserve(self, req=None, attestation=None):
        return self.ledger.reserve(req or request(), quote() if attestation is None else attestation)

    def child(self, mode, key):
        return [sys.executable, "-B", __file__, "--worker", mode,
                str(self.db), str(self.anchor), key]

    def test_production_always_denied(self):
        with self.assertRaises(BudgetDenied):
            authorize_production()
        with self.assertRaises(BudgetDenied):
            replace(POLICY, organization_id="org-real")
        self.assertFalse(self.ledger.inspect()["production_authorized"])

    def test_authentication_and_strict_shapes(self):
        fake = quote()
        fake["payload"]["remaining_micros"] += USD
        cases = [None, {}, fake, signed("credit", quote()["payload"], b"x"*32),
                 quote(scope="a"*64), quote(remaining_micros=True),
                 quote(remaining_micros=1.0), quote(unknown="x"), quote(source_sha256="bad")]
        for case in cases:
            with self.subTest(case=type(case).__name__), self.assertRaises(BudgetDenied):
                self.ledger.reserve(request(), case)
        self.assertEqual(self.ledger.inspect()["count"], 0)

    def test_safety_revocation_is_durable(self):
        root=Path(self.temp.name)
        for flag in ("verified", "promotional_only", "cash_blocked", "all_consumers_governed", "eligible"):
            with self.subTest(flag=flag):
                db=root/(flag+".sqlite")
                anchor=root/"independent"/(flag+".sqlite")
                ledger=FixtureLedger.enroll(db,anchor,POLICY,KEY,clock=lambda: self.now)
                with self.assertRaises(BudgetDenied):
                    ledger.reserve(request(),quote(**{flag:False}))
                reopened=FixtureLedger(db,anchor,POLICY,KEY,clock=lambda: self.now)
                self.assertTrue(reopened.inspect()["breached"])
                with self.assertRaises(BudgetDenied):
                    reopened.reserve(request(),quote())

    def test_expiry_staleness_and_quote_window(self):
        for q in (quote(at=NOW-301), quote(at=NOW+1), quote(price_valid_until=NOW+89)):
            with self.assertRaises(BudgetDenied):
                self.reserve(attestation=q)
        self.now = POLICY.expires_at-359
        with self.assertRaises(BudgetDenied):
            self.reserve(attestation=quote(at=self.now, price_valid_until=self.now+360))

    def test_integer_bound_and_category_caps(self):
        self.assertEqual(self.reserve(request("a", 22500)), 45*USD)
        self.assertEqual(self.reserve(request("b", 15000, "mterm")), 30*USD)
        self.assertEqual(self.reserve(request("c", 7500, "creative")), 15*USD)
        for r in (request("d",1), request("e",1,"mjobs"), request("f",1,"reserve"),
                  replace(request("g"), input_tokens=True), replace(request("h"), output_tokens=32769),
                  replace(request("i"), endpoint="/v1/images/generations"),
                  replace(request("j"), model="fixture-other"), replace(request("k"), payload_sha256="bad")):
            with self.assertRaises(BudgetDenied):
                self.reserve(r)
        self.assertEqual(self.ledger.inspect()["charged_micros"], 90*USD)

    def test_remaining_floor_and_no_replenishment(self):
        self.reserve(request("a", 500), quote(remaining_micros=11*USD))
        self.now += 1
        with self.assertRaises(BudgetDenied):
            self.reserve(request("b",1), quote(at=self.now, remaining_micros=100*USD))
        self.assertEqual(self.reopen().inspect()["lowest_remaining_micros"],11*USD)

    def test_signed_evidence_replay_and_conflict(self):
        self.reserve()
        self.now += 1
        self.reserve(request("b"), quote(at=self.now))
        with self.assertRaises(BudgetDenied):
            self.reserve(request("c"),quote())
        with self.assertRaises(BudgetDenied):
            self.reserve(request("d"),quote(at=self.now,remaining_micros=99*USD))
        self.assertTrue(self.reopen().inspect()["breached"])

    def test_dispatch_rechecks_exact_request_and_price(self):
        req=request()
        self.reserve(req)
        with self.assertRaises(BudgetDenied):
            self.ledger.claim(replace(req,payload_sha256="a"*64),quote())
        self.now+=1
        with self.assertRaises(BudgetDenied):
            self.ledger.claim(req,quote(at=self.now, output_price=PRICE+1))
        self.now+=1
        token=self.ledger.claim(req,quote(at=self.now))
        self.assertTrue(token.startswith("fixture-dispatch-"))
        with self.assertRaises(BudgetDenied):
            self.reopen().claim(req,quote(at=self.now))
        with self.assertRaises(BudgetDenied):
            self.ledger.cancel_unclaimed(req.key)

    def test_unclaimed_cancel_is_final(self):
        req=request()
        self.reserve(req)
        self.ledger.cancel_unclaimed(req.key)
        self.ledger.cancel_unclaimed(req.key)
        self.assertEqual(self.reopen().inspect()["charged_micros"],0)
        for op in (lambda:self.reserve(req), lambda:self.ledger.claim(req,quote())):
            with self.assertRaises(BudgetDenied):
                op()

    def test_unknown_dispatch_survives_crash_and_expiry(self):
        req=request()
        self.reserve(req)
        child=subprocess.run(self.child("claim-crash",req.key),timeout=20)
        self.assertEqual(child.returncode,92)
        self.now=POLICY.expires_at+1
        ledger=self.reopen()
        self.assertEqual(ledger.inspect()["unresolved_micros"],USD)
        with self.assertRaises(BudgetDenied):
            ledger.cancel_unclaimed(req.key)
        with self.assertRaises(BudgetDenied):
            ledger.claim(req,quote(at=self.now))

    def test_settlement_requires_signed_bound_receipt(self):
        req=request()
        self.reserve(req)
        token=self.ledger.claim(req,quote())
        bad=receipt(req,token,0)
        bad["payload"]["dispatch_token"]="wrong"
        for value in (bad,receipt(req,"wrong"),receipt(req,token,payload_sha256="a"*64),
                      receipt(req,token,0,outcome="billed"),receipt(req,token,1,outcome="not_billed")):
            with self.assertRaises(BudgetDenied):
                self.ledger.settle(value)
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],USD)
        self.now=POLICY.expires_at+1
        good=receipt(req,token,USD//2,at=self.now)
        self.ledger.settle(good)
        self.reopen().settle(good)
        self.assertEqual(self.ledger.inspect()["charged_micros"],USD//2)
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],0)

    def test_signed_overage_and_conflict_engage_breaker(self):
        req=request()
        self.reserve(req)
        token=self.ledger.claim(req,quote())
        overage=receipt(req,token,USD+1)
        with self.assertRaises(BudgetDenied):
            self.ledger.settle(overage)
        with self.assertRaises(BudgetDenied):
            self.reopen().settle(overage)
        self.assertTrue(self.reopen().inspect()["breached"])
        self.assertEqual(self.ledger.inspect()["charged_micros"],USD+1)
        with self.assertRaises(BudgetDenied):
            self.ledger.settle(receipt(req,token,USD+2))
        self.assertEqual(self.ledger.inspect()["charged_micros"],USD+2)
        with self.assertRaises(BudgetDenied):
            self.reserve(request("b"))

    def test_receipt_reuse_across_requests(self):
        a,b=request("a"),request("b")
        for r in (a,b):self.reserve(r)
        x,y=self.ledger.claim(a,quote()),self.ledger.claim(b,quote())
        self.ledger.settle(receipt(a,x,USD//2))
        with self.assertRaises(BudgetDenied):
            self.ledger.settle(receipt(b,y,USD//2))
        self.assertTrue(self.reopen().inspect()["breached"])
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],USD)

    def test_clock_rollback_after_denied_attempt(self):
        self.now+=60
        with self.assertRaises(BudgetDenied):
            self.reserve(attestation={})
        self.now-=1
        with self.assertRaises(BudgetDenied):
            self.reserve(attestation=quote(at=self.now))
        self.assertTrue(self.reopen().inspect()["breached"])

    def test_missing_files_and_duplicate_enrollment(self):
        with self.assertRaises(BudgetDenied):
            FixtureLedger.enroll(self.db,self.anchor,POLICY,KEY,clock=lambda: NOW)
        self.anchor.unlink()
        with self.assertRaises(BudgetDenied):
            self.reopen()
        self.assertFalse(self.anchor.exists())

    def test_wrong_scope_key_and_anchor(self):
        for pol,key in ((replace(POLICY,ledger_id="fixture-other"),KEY),(POLICY,b"z"*32)):
            with self.assertRaises(BudgetDenied):
                FixtureLedger(self.db,self.anchor,pol,key,clock=lambda: NOW)
        other=Path(self.temp.name)/"unrelated.sqlite"
        shutil.copy2(self.db,other)
        with self.assertRaises(BudgetDenied):
            FixtureLedger(self.db,other,POLICY,KEY,clock=lambda: NOW)

    def test_database_tamper_and_single_file_rollback(self):
        backup=Path(self.temp.name)/"backup.sqlite"
        shutil.copy2(self.db,backup)
        self.reserve()
        shutil.copy2(backup,self.db)
        with self.assertRaises(BudgetDenied):
            self.reopen()
        with self.assertRaises(BudgetDenied):
            self.ledger.reserve(request("b"),quote())

    def test_modified_snapshot_rejected(self):
        with closing(sqlite3.connect(self.db)) as conn:
            conn.execute("UPDATE snapshot SET payload='{}' WHERE id=1")
            conn.commit()
        with self.assertRaises(BudgetDenied):
            self.reopen()

    def test_modified_schema_rejected(self):
        with closing(sqlite3.connect(self.anchor)) as conn:
            conn.execute("CREATE TABLE unexpected(id INTEGER)")
            conn.commit()
        with self.assertRaises(BudgetDenied):
            self.ledger.inspect()

    def test_anchor_only_rollback_rejected(self):
        backup=Path(self.temp.name)/"old-anchor.sqlite"
        shutil.copy2(self.anchor,backup)
        self.reserve()
        shutil.copy2(backup,self.anchor)
        with self.assertRaises(BudgetDenied):
            self.reopen()

    def test_dispatch_refreshed_balance_and_zero_receipt(self):
        req=request()
        self.reserve(req)
        self.now+=1
        with self.assertRaises(BudgetDenied):
            self.ledger.claim(req,quote(at=self.now,remaining_micros=10*USD))
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],USD)
        self.ledger.cancel_unclaimed(req.key)
        self.assertEqual(self.ledger.inspect()["charged_micros"],0)
        # Separate fixture proves a zero-cost receipt can reconcile a claimed hold.
        root=Path(self.temp.name)
        self.db=root/"zero.sqlite";self.anchor=root/"independent"/"zero.sqlite"
        self.ledger=FixtureLedger.enroll(self.db,self.anchor,POLICY,KEY,clock=lambda: self.now)
        q=quote(at=self.now)
        self.ledger.reserve(req,q)
        token=self.ledger.claim(req,q)
        self.ledger.settle(receipt(req,token,0,at=self.now))
        self.assertEqual(self.reopen().inspect()["unresolved_micros"],0)
        self.assertEqual(self.ledger.inspect()["charged_micros"],0)

    def test_concurrent_claim_is_single_use(self):
        req=request()
        self.reserve(req)
        children=[subprocess.Popen(self.child("claim",req.key)) for _ in range(4)]
        try:
            codes=[p.wait(timeout=25) for p in children]
        finally:
            for p in children:
                if p.poll() is None:p.kill();p.wait()
        self.assertEqual(sorted(codes),[0,20,20,20])
        self.assertEqual(self.reopen().inspect()["dispatched_count"],1)
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],USD)

    def test_threads_and_processes_share_cap(self):
        def attempt(key):
            try:
                self.reopen().reserve(request(key,20000),quote())
                return True
            except BudgetDenied:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(attempt,["a","b","c","d"])),1)
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],40*USD)
        # Use a fresh independently enrolled fixture for process contention.
        root=Path(self.temp.name)
        self.db=root/"process.sqlite";self.anchor=root/"independent"/"process-anchor.sqlite"
        self.ledger=FixtureLedger.enroll(self.db,self.anchor,POLICY,KEY,clock=lambda: NOW)
        children=[subprocess.Popen(self.child("compete",f"child-{i}")) for i in range(4)]
        try:
            codes=[p.wait(timeout=25) for p in children]
        finally:
            for p in children:
                if p.poll() is None:p.kill();p.wait()
        self.assertEqual(sorted(codes),[0,20,20,20])
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],40*USD)

    def test_real_process_crash_between_anchor_and_commit(self):
        child=subprocess.run(self.child("anchor-crash","crash"),timeout=20)
        self.assertEqual(child.returncode,91)
        with self.assertRaises(BudgetDenied):
            self.reopen()
        with self.assertRaises(BudgetDenied):
            self.ledger.reserve(request("other"),quote())


if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--worker":
        raise SystemExit(worker(*sys.argv[2:]))
    unittest.main(verbosity=2)
