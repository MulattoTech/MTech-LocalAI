"""Legacy offline cloud-admission prototype. Does NOT call any provider.

Retained for regression compatibility only. Caller-supplied boolean evidence is
not a billing attestation. Do not wire this prototype to a live dispatcher.
See satelligence_credit_gate.py for the stricter fixture-only Slice 03 model.

All money is integer USD microdollars. Only a separately trusted billing
adapter may supply CreditEvidence and verified settlement; neither a model
nor a GUI input can attest these fields. Until that adapter is qualified, no
production cloud request is authorized by this module.
"""
from __future__ import annotations
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import os
import sqlite3
import time

USD = 1_000_000
SAFETY_RESERVE = 10 * USD
INITIATIVE_CAP = 90 * USD
CATEGORY_CAPS = {"satelligence": 45*USD, "mterm": 30*USD, "creative": 15*USD}
MAX_EVIDENCE_AGE = 300
MIN_EXPIRY_HEADROOM = 360

class BudgetDenied(RuntimeError):
    """No cloud request may proceed."""

@dataclass(frozen=True)
class CreditEvidence:
    grant_id: str
    organization_id: str
    project_id: str
    remaining_micros: int
    observed_at: int  # UTC Unix seconds
    expires_at: int
    verified: bool
    promotional_only: bool
    cash_blocked: bool
    all_consumers_governed: bool

def text_cost_bound(input_tokens: int, output_tokens: int,
                    input_price_micros_per_million: int,
                    output_price_micros_per_million: int) -> int:
    """Conservative text-only upper bound from trusted pricing/token bounds.

    Do not use for image, storage, paid tools, or other surcharges. Output
    budget must include reasoning tokens. Never assume cache discounts.
    """
    values = (input_tokens, output_tokens, input_price_micros_per_million,
              output_price_micros_per_million)
    if any(type(v) is not int or v <= 0 or v > 10**12 for v in values):
        raise BudgetDenied("invalid trusted pricing or token bound")
    return sum((tokens * rate + 999_999) // 1_000_000
               for tokens, rate in ((input_tokens, input_price_micros_per_million),
                                   (output_tokens, output_price_micros_per_million)))

def _valid_id(value: str) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 256

def _validate(e: CreditEvidence | None, now: int) -> CreditEvidence:
    if (not isinstance(e, CreditEvidence) or
        any(flag is not True for flag in (e.verified, e.promotional_only,
                    e.cash_blocked, e.all_consumers_governed))):
        raise BudgetDenied("trusted promotional-only preflight not established")
    if not all(_valid_id(v) for v in (e.grant_id, e.organization_id, e.project_id)):
        raise BudgetDenied("invalid grant or project scope")
    if (type(e.remaining_micros) is not int or not 0 <= e.remaining_micros <= 10**12
            or type(e.observed_at) is not int or type(e.expires_at) is not int
            or not 0 <= now-e.observed_at <= MAX_EVIDENCE_AGE
            or e.expires_at-now < MIN_EXPIRY_HEADROOM):
        raise BudgetDenied("credit evidence stale, invalid, or expiring")
    return e

class Ledger:
    """One trusted local SQLite ledger per grant/project; never reset on expiry.

    An outstanding reservation remains charged against available capacity
    until trusted provider usage is reconciled. No timeout-based release.
    Independent processes must share this exact ledger; external spending
    that cannot be governed is a reason to deny admission.
    """
    def __init__(self, path: Path, *, initialize: bool = False):
        self.path = Path(path).absolute()
        try:
            if initialize:
                # Only a trusted, explicit first-enrollment operation may create
                # a ledger; a missing file during ordinary use must not reset spend.
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            with closing(self._connect()) as db:
                if not initialize:
                    db.execute("SELECT grant_id,organization_id,project_id,expires_at,last_seen,breached FROM scope LIMIT 0")
                    db.execute("SELECT key,category,held,actual FROM reservations LIMIT 0")
                    return
                db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE scope (
                    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                    grant_id TEXT NOT NULL, organization_id TEXT NOT NULL,
                    project_id TEXT NOT NULL, expires_at INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL, breached INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE reservations (
                    key TEXT PRIMARY KEY, category TEXT NOT NULL,
                    held INTEGER NOT NULL CHECK(held>0),
                    actual INTEGER CHECK(actual>=0));
                COMMIT;
                """)
        except (sqlite3.Error, OSError):
            raise BudgetDenied("budget ledger unavailable") from None

    def _connect(self):
        return sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                               timeout=5, isolation_level=None)

    def reserve(self, key: str, category: str, maximum_micros: int,
                evidence: CreditEvidence | None) -> None:
        if not _valid_id(key) or category not in CATEGORY_CAPS:
            raise BudgetDenied("unsupported request or spending category")
        if type(maximum_micros) is not int or not 0 < maximum_micros <= INITIATIVE_CAP:
            raise BudgetDenied("invalid maximum request cost")
        try:
            with closing(self._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                now = int(time.time())
                e = _validate(evidence, now)
                scope = (e.grant_id, e.organization_id, e.project_id, e.expires_at)
                row = db.execute("SELECT grant_id,organization_id,project_id,expires_at,"
                                 "last_seen,breached FROM scope WHERE singleton=1").fetchone()
                if row is None:
                    db.execute("INSERT INTO scope VALUES (1,?,?,?,?,?,0)", (*scope,now))
                elif row[:4] != scope or row[4] > now or row[5]:
                    raise BudgetDenied("scope, clock, or financial circuit breaker denied")
                if db.execute("SELECT 1 FROM reservations WHERE key=?", (key,)).fetchone():
                    raise BudgetDenied("duplicate reservation; do not retry automatically")
                total, category_total = db.execute(
                    "SELECT COALESCE(SUM(COALESCE(actual,held)),0),"
                    "COALESCE(SUM(CASE WHEN category=? THEN COALESCE(actual,held) ELSE 0 END),0)"
                    " FROM reservations", (category,)).fetchone()
                # Intentionally conservative: may double-count already reported
                # costs in refreshed remaining balance, but never credit them twice.
                ceiling = min(INITIATIVE_CAP, max(0, e.remaining_micros-SAFETY_RESERVE))
                if (total+maximum_micros > ceiling or
                        category_total+maximum_micros > CATEGORY_CAPS[category]):
                    raise BudgetDenied("insufficient promotional or category allowance")
                db.execute("INSERT INTO reservations VALUES (?,?,?,NULL)",
                           (key,category,maximum_micros))
                db.execute("UPDATE scope SET last_seen=? WHERE singleton=1", (now,))
                db.commit()
        except sqlite3.Error:
            raise BudgetDenied("atomic reservation failed; cloud request denied") from None

    def settle(self, key: str, actual_micros: int, *, usage_verified: bool) -> None:
        if (not _valid_id(key) or usage_verified is not True or
            type(actual_micros) is not int or not 0 <= actual_micros <= 10**12):
            raise BudgetDenied("unverified settlement; retain original reservation")
        try:
            with closing(self._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT held,actual FROM reservations WHERE key=?",
                                 (key,)).fetchone()
                if row is None:
                    raise BudgetDenied("unknown reservation")
                held, old_actual = row
                if old_actual is not None:
                    if old_actual != actual_micros:
                        db.execute("UPDATE scope SET breached=1 WHERE singleton=1")
                        db.commit()
                        raise BudgetDenied("contradictory settlement; circuit breaker engaged")
                    return
                db.execute("UPDATE reservations SET actual=? WHERE key=?", (actual_micros,key))
                if actual_micros > held:
                    db.execute("UPDATE scope SET breached=1 WHERE singleton=1")
                    db.commit()
                    raise BudgetDenied("provider charge exceeded reservation; circuit breaker engaged")
                db.commit()
        except sqlite3.Error:
            raise BudgetDenied("settlement failed; retain reservation") from None
