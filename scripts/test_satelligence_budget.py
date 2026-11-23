"""Offline synthetic tests for the proposed cloud admission boundary."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import tempfile
import time
import unittest

from satelligence_budget import BudgetDenied, CreditEvidence, Ledger, text_cost_bound

USD = 1_000_000

class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "ledger.sqlite"
        self.ledger = Ledger(self.path, initialize=True)
        self.now = int(time.time())
        self.evidence = CreditEvidence("synthetic-grant", "synthetic-org",
            "synthetic-project", 100 * USD, self.now, self.now + 3600,
            True, True, True, True)
    def tearDown(self):
        self.temp.cleanup()
    def reserve(self, key, cost, category="satelligence", evidence=None):
        return self.ledger.reserve(key, category, cost,
            self.evidence if evidence is None else evidence)
    def test_missing_unverified_stale_and_expiring(self):
        with self.assertRaises(BudgetDenied):
            self.ledger.reserve("missing", "satelligence", USD, None)
        for evidence in (
            replace(self.evidence, verified=False),
            replace(self.evidence, promotional_only=False),
            replace(self.evidence, cash_blocked=False),
            replace(self.evidence, all_consumers_governed=False),
            replace(self.evidence, observed_at=self.now-600),
            replace(self.evidence, observed_at=self.now+60),
            replace(self.evidence, expires_at=self.now+30),
        ):
            with self.assertRaises(BudgetDenied):
                self.reserve("rejected", USD, evidence=evidence)
    def test_category_and_reserve(self):
        for category in ("mjobs", "tacticus", "reserve"):
            with self.assertRaises(BudgetDenied):
                self.reserve("excluded", USD, category=category)
        with self.assertRaises(BudgetDenied):
            self.reserve("too-big", 46*USD)
        with self.assertRaises(BudgetDenied):
            self.reserve("low-balance", USD,
                         evidence=replace(self.evidence, remaining_micros=10*USD))
        self.reserve("a", 45*USD)
        self.reserve("b", 30*USD, "mterm")
        self.reserve("c", 15*USD, "creative")
        with self.assertRaises(BudgetDenied):
            self.reserve("d", 1)
    def test_durable_unknown_and_reconciliation(self):
        self.reserve("a", 40*USD)
        self.ledger = Ledger(self.path)
        with self.assertRaises(BudgetDenied):
            self.reserve("b", 6*USD)
        with self.assertRaises(BudgetDenied):
            self.ledger.settle("a", 0, usage_verified=False)
        self.ledger.settle("a", 4*USD, usage_verified=True)
        self.ledger.settle("a", 4*USD, usage_verified=True)
        self.reserve("b", 40*USD)
        with self.assertRaises(BudgetDenied):
            self.reserve("a", 1)
    def test_breach_blocks_future_requests(self):
        self.reserve("a", USD)
        with self.assertRaises(BudgetDenied):
            self.ledger.settle("a", USD+1, usage_verified=True)
        with self.assertRaises(BudgetDenied):
            self.reserve("b", 1)
    def test_scope_pinned(self):
        self.reserve("a", 1)
        with self.assertRaises(BudgetDenied):
            self.reserve("b", 1, evidence=replace(self.evidence, project_id="other"))
    def test_concurrent_reservations(self):
        def attempt(key):
            try:
                Ledger(self.path).reserve(key, "satelligence", 40*USD, self.evidence)
                return True
            except BudgetDenied:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, ["a", "b"])), 1)
    def test_missing_ledger_is_not_recreated(self):
        self.reserve("a", USD)
        self.path.unlink()
        with self.assertRaises(BudgetDenied):
            Ledger(self.path)
        self.assertFalse(self.path.exists())
    def test_explicit_initialization_cannot_reset_existing_ledger(self):
        self.reserve("a", USD)
        with self.assertRaises(BudgetDenied):
            Ledger(self.path, initialize=True)
        with self.assertRaises(BudgetDenied):
            Ledger(self.path).reserve("a", "satelligence", USD, self.evidence)
    def test_text_price_rounding(self):
        self.assertEqual(text_cost_bound(1, 1, 1, 1), 2)
        self.assertEqual(text_cost_bound(1000, 2000, 5*USD, 25*USD), 55_000)
        for args in [(0,1,1,1), (1,0,1,1), (1,1,0,1), (True,1,1,1)]:
            with self.assertRaises(BudgetDenied):
                text_cost_bound(*args)

if __name__ == "__main__":
    unittest.main()
