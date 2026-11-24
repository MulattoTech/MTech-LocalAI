"""Offline-only Slice 03 credit gate, using synthetic identities and attestations.

This is deliberately NOT a billing adapter, network dispatcher, or source of
production authorization. A separate trusted authority must independently
establish eligibility, cash protection, pricing and exclusive governance.
The second SQLite file models a protected monotonic anchor in fixtures; it is
not a security boundary against a user who controls both files and the key.
"""
from __future__ import annotations

from contextlib import closing
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
import hashlib
import hmac
import json
import os
import re
import sqlite3
import time
import uuid

from satelligence_budget import (
    BudgetDenied, CATEGORY_CAPS, INITIATIVE_CAP, SAFETY_RESERVE,
    MAX_EVIDENCE_AGE, MIN_EXPIRY_HEADROOM, text_cost_bound,
)

_VERSION = 2
_MAX_TIME = 253402300799
_MAX_MONEY = 10**12
_MAX_ROWS = 2048
_MAX_RECEIPTS = 4096
_MAX_STATE_BYTES = 4 * 1024 * 1024
_ID = re.compile(r"[A-Za-z0-9_-]{1,128}", re.ASCII)
_FIXTURE_ID = re.compile(r"fixture-[A-Za-z0-9_-]{1,112}", re.ASCII)
_HEX = re.compile(r"[0-9a-f]{64}", re.ASCII)
_STATE_SQL = (
    "CREATE TABLE snapshot (id INTEGER PRIMARY KEY CHECK(id=1), "
    "payload TEXT NOT NULL, mac TEXT NOT NULL)"
)
_ANCHOR_SQL = (
    "CREATE TABLE anchor (id INTEGER PRIMARY KEY CHECK(id=1), "
    "generation INTEGER NOT NULL, mac TEXT NOT NULL)"
)
_CREDIT_FIELDS = {
    "scope", "observed_at", "remaining_micros", "price_valid_until",
    "input_price", "output_price", "verified", "promotional_only",
    "cash_blocked", "all_consumers_governed", "eligible", "source_sha256",
}
_RECEIPT_FIELDS = {
    "scope", "key", "dispatch_token", "payload_sha256",
    "provider_receipt_id", "observed_at", "actual_micros", "outcome",
    "source_sha256",
}
_SAFETY_FLAGS = (
    "verified", "promotional_only", "cash_blocked", "all_consumers_governed",
    "eligible",
)


def authorize_production(*_args, **_kwargs):
    """No fixture result, signed or otherwise, can authorize a paid request."""
    raise BudgetDenied("production billing verification is not implemented")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _sha(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _mac(key, kind, value):
    return hmac.new(key, b"satelligence-fixture-v2:" + kind.encode("ascii") +
                    b"\0" + _canonical(value), hashlib.sha256).hexdigest()


def _match(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _need(condition, message):
    if not condition:
        raise BudgetDenied(message)


@dataclass(frozen=True)
class FixturePolicy:
    ledger_id: str
    grant_id: str
    organization_id: str
    project_id: str
    model: str
    endpoint: str
    expires_at: int

    def __post_init__(self):
        _need(all(_match(_FIXTURE_ID, getattr(self, name)) for name in
                  ("ledger_id", "grant_id", "organization_id", "project_id", "model")),
              "synthetic policy identities required")
        _need(type(self.endpoint) is str and self.endpoint == "/v1/responses" and
              _integer(self.expires_at, 1, _MAX_TIME),
              "invalid fixture endpoint or expiry")

    def digest(self):
        return _sha(asdict(self))


@dataclass(frozen=True)
class TextRequest:
    key: str
    category: str
    payload_sha256: str
    model: str
    endpoint: str
    input_tokens: int
    output_tokens: int
    deadline_seconds: int


def _validate_request(req, policy):
    _need(type(req) is TextRequest, "text-only fixture request required")
    _need(_match(_ID, req.key) and type(req.category) is str and
          req.category in CATEGORY_CAPS and _match(_HEX, req.payload_sha256),
          "invalid fixture request or category")
    _need(type(req.model) is str and type(req.endpoint) is str and
          req.model == policy.model and req.endpoint == policy.endpoint,
          "fixture model or endpoint mismatch")
    _need(_integer(req.input_tokens, 1, 1_000_000) and
          _integer(req.output_tokens, 1, 32768) and
          _integer(req.deadline_seconds, 1, 300), "invalid bounded text request")
    return asdict(req)


def _verify(key, envelope, kind, fields):
    _need(type(envelope) is dict and set(envelope) == {"kind", "payload", "mac"}
          and envelope["kind"] == kind and _match(_HEX, envelope["mac"]),
          "invalid synthetic attestation envelope")
    payload = envelope["payload"]
    _need(type(payload) is dict and set(payload) == fields,
          "invalid synthetic attestation fields")
    # Only bounded scalar fields are accepted. No nested objects, arbitrary
    # deserialization, duplicate JSON field parsing, or caller-supplied code.
    _need(all(type(v) in (str, int, bool) and
              (type(v) is not str or len(v) <= 256) and
              (type(v) is not int or -_MAX_MONEY <= v <= _MAX_MONEY)
              for v in payload.values()), "invalid attestation value")
    _need(hmac.compare_digest(_mac(key, kind, payload), envelope["mac"]),
          "synthetic attestation authentication failed")
    return dict(payload), envelope["mac"]


def _charged(row):
    if row["state"] == "cancelled":
        return 0
    if row["state"] == "settled":
        return row["actual"]
    return row["held"]


def _totals(state, category=None):
    return sum(_charged(r) for r in state["rows"].values()
               if category is None or r["request"]["category"] == category)


def _safe_path(path):
    path = Path(path).absolute()
    try:
        _need(path.parent.resolve(strict=True) == path.parent,
              "noncanonical fixture storage directory")
        _need(not path.is_symlink(), "symlink fixture storage rejected")
    except OSError:
        raise BudgetDenied("fixture storage directory unavailable") from None
    return path


def _check_file(path):
    try:
        stat = path.stat()
        _need(path.is_file() and not path.is_symlink() and stat.st_nlink == 1,
              "invalid fixture storage file")
    except OSError:
        raise BudgetDenied("fixture storage missing; no automatic enrollment") from None


def _connect(path):
    _check_file(path)
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=5,
                         isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA synchronous=FULL")
        _need(db.execute("PRAGMA journal_mode").fetchone()[0] == "delete",
              "unexpected fixture journal mode")
        return db
    except BaseException:
        db.close()
        raise


def _schema(db, table, ddl):
    expected = [("table", table, ddl)]
    actual = db.execute("SELECT type,name,sql FROM sqlite_master "
                        "WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    _need(actual == expected and db.execute("PRAGMA user_version").fetchone()[0] == _VERSION,
          "fixture storage schema mismatch")


class FixtureLedger:
    """A serialized fixture reservation ledger and separate checkpoint model.

    Both stores are opened read/write without creation on normal use. All
    transactions acquire the ledger lock before the anchor lock. The anchor
    commits first, while the ledger transaction remains locked; interruption
    between commits leaves a mismatch that denies *all* subsequent operations.
    No automatic repair, TTL release, live provider call or cash authority.
    """

    def __init__(self, path, anchor, policy, key, *, clock=None):
        self._configure(path, anchor, policy, key, clock)
        self.inspect()

    def _configure(self, path, anchor, policy, key, clock):
        _need(type(policy) is FixturePolicy and type(key) is bytes and len(key) == 32,
              "fixture policy and 32-byte test authentication key required")
        self.path, self.anchor = _safe_path(path), _safe_path(anchor)
        _need(self.path != self.anchor and self.path.parent != self.anchor.parent,
              "distinct fixture anchor location required")
        self._policy, self._key = policy, key
        self._binding = _sha([str(self.path), str(self.anchor)])
        self._clock = clock if clock is not None else lambda: int(time.time())
        _need(callable(self._clock), "invalid fixture clock")

    def _now(self):
        try:
            now = self._clock()
        except Exception:
            raise BudgetDenied("fixture clock unavailable") from None
        _need(_integer(now, 0, _MAX_TIME), "invalid fixture clock")
        return now

    @classmethod
    def enroll(cls, path, anchor, policy, key, *, clock=None):
        """Explicit new fixture enrollment; never overwrite or heal either store."""
        self = cls.__new__(cls)
        self._configure(path, anchor, policy, key, clock)
        now = self._now()
        _need(policy.expires_at - now >= MIN_EXPIRY_HEADROOM,
              "fixture grant too close to expiry for enrollment")
        try:
            _need(not self.path.exists() and not self.anchor.exists(),
                  "fixture enrollment cannot replace existing storage")
            for file in (self.path, self.anchor):
                fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            state = {
                "version": _VERSION, "policy": policy.digest(),
                "binding": self._binding, "enrollment": uuid.uuid4().hex,
                "generation": 0, "last_seen": now, "breached": False,
                "credit_at": -1, "credit_seal": "", "floor": None,
                "rows": {}, "receipts": {},
            }
            seal = _mac(key, "state", state)
            with closing(_connect(self.path)) as db, closing(_connect(self.anchor)) as anchor_db:
                db.execute("BEGIN IMMEDIATE")
                anchor_db.execute("BEGIN IMMEDIATE")
                db.execute(_STATE_SQL)
                anchor_db.execute(_ANCHOR_SQL)
                db.execute("PRAGMA user_version=2")
                anchor_db.execute("PRAGMA user_version=2")
                db.execute("INSERT INTO snapshot VALUES (1,?,?)",
                           (_canonical(state).decode("ascii"), seal))
                anchor_db.execute("INSERT INTO anchor VALUES (1,0,?)", (seal,))
                anchor_db.commit()
                db.commit()
        except (OSError, sqlite3.Error):
            # An interrupted enrollment is intentionally not erased/retried.
            raise BudgetDenied("fixture enrollment failed; preserve storage") from None
        self.inspect()
        return self

    def _load(self, db, anchor):
        _schema(db, "snapshot", _STATE_SQL)
        _schema(anchor, "anchor", _ANCHOR_SQL)
        lengths = db.execute("SELECT id,length(payload),length(mac) FROM snapshot").fetchall()
        _need(len(lengths) == 1 and lengths[0][0] == 1 and
              _integer(lengths[0][1], 1, _MAX_STATE_BYTES) and lengths[0][2] == 64,
              "invalid fixture snapshot")
        payload, seal = db.execute("SELECT payload,mac FROM snapshot WHERE id=1").fetchone()
        _need(type(payload) is str and _match(_HEX, seal),
              "invalid fixture snapshot encoding")
        state = json.loads(payload)
        _need(type(state) is dict and _canonical(state).decode("ascii") == payload and
              hmac.compare_digest(_mac(self._key, "state", state), seal),
              "fixture snapshot authentication failed")
        _need(set(state) == {"version", "policy", "binding", "enrollment", "generation",
              "last_seen", "breached", "credit_at", "credit_seal", "floor", "rows", "receipts"}
              and state["version"] == _VERSION and state["policy"] == self._policy.digest()
              and state["binding"] == self._binding and _integer(state["generation"], 0, 2**63-2)
              and _integer(state["last_seen"], 0, _MAX_TIME)
              and type(state["breached"]) is bool and type(state["rows"]) is dict
              and len(state["rows"]) <= _MAX_ROWS and type(state["receipts"]) is dict
              and len(state["receipts"]) <= _MAX_RECEIPTS,
              "fixture snapshot scope or structure mismatch")
        checkpoints = anchor.execute("SELECT id,generation,mac FROM anchor").fetchall()
        _need(checkpoints == [(1, state["generation"], seal)],
              "fixture anchor mismatch; rollback or incomplete commit")
        return state, seal

    def _commit_main(self, db):
        """Separated for process-termination fault injection in the test suite."""
        db.commit()

    def _persist(self, db, anchor, state, old_seal, new_state):
        new_state["generation"] = state["generation"] + 1
        payload = _canonical(new_state)
        _need(len(payload) <= _MAX_STATE_BYTES, "fixture journal capacity exceeded")
        seal = _mac(self._key, "state", new_state)
        changed = db.execute("UPDATE snapshot SET payload=?,mac=? WHERE id=1 AND mac=?",
                             (payload.decode("ascii"), seal, old_seal)).rowcount
        _need(changed == 1, "fixture snapshot compare-and-swap failed")
        changed = anchor.execute("UPDATE anchor SET generation=?,mac=? "
                                 "WHERE id=1 AND generation=? AND mac=?",
                                 (new_state["generation"], seal,
                                  state["generation"], old_seal)).rowcount
        _need(changed == 1, "fixture anchor compare-and-swap failed")
        # Deny on any interruption before both durable commits; no receipt
        # or dispatch marker can leave this method before successful completion.
        anchor.commit()
        self._commit_main(db)

    def _transaction(self, operation=None):
        try:
            _check_file(self.path)
            _check_file(self.anchor)
            _need(not os.path.samefile(self.path, self.anchor), "fixture stores alias")
            with closing(_connect(self.path)) as db, closing(_connect(self.anchor)) as anchor:
                db.execute("BEGIN IMMEDIATE")
                anchor.execute("BEGIN IMMEDIATE")
                state, seal = self._load(db, anchor)
                if operation is None:
                    return self._summary(state)
                now = self._now()
                next_state = deepcopy(state)
                denied = None
                result = None
                if now < state["last_seen"]:
                    next_state["breached"] = True
                    denied = BudgetDenied("clock rollback; fixture circuit breaker engaged")
                else:
                    next_state["last_seen"] = now
                    try:
                        result = operation(next_state, now)
                    except BudgetDenied as exc:
                        # Persist deliberate safety observations and high-water
                        # time even when admission is denied.
                        denied = exc
                if next_state != state:
                    self._persist(db, anchor, state, seal, next_state)
                if denied is not None:
                    raise denied
                return result
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, RecursionError, OverflowError):
            raise BudgetDenied("fixture storage or evidence unavailable; deny") from None

    @staticmethod
    def _summary(state):
        rows = state["rows"].values()
        return {
            "fixture_only": True, "production_authorized": False,
            "generation": state["generation"], "breached": state["breached"],
            "count": len(state["rows"]), "lowest_remaining_micros": state["floor"],
            "charged_micros": _totals(state),
            "unresolved_micros": sum(r["held"] for r in rows
                                     if r["state"] in ("reserved", "dispatched")),
            "dispatched_count": sum(r["state"] == "dispatched" for r in rows),
        }

    def inspect(self):
        """Return authenticated fixture aggregates, never a production permit."""
        return self._transaction()

    def _credit(self, state, now, envelope, deadline):
        _need(not state["breached"], "fixture circuit breaker engaged")
        q, seal = _verify(self._key, envelope, "credit", _CREDIT_FIELDS)
        _need(q["scope"] == self._policy.digest() and _match(_HEX, q["source_sha256"]),
              "fixture credit scope or provenance mismatch")
        _need(_integer(q["observed_at"], 0, _MAX_TIME) and
              0 <= now-q["observed_at"] <= MAX_EVIDENCE_AGE and
              _integer(q["remaining_micros"], 0, _MAX_MONEY) and
              _integer(q["price_valid_until"], 0, _MAX_TIME) and
              _integer(q["input_price"], 1, _MAX_MONEY) and
              _integer(q["output_price"], 1, _MAX_MONEY) and
              all(type(q[f]) is bool for f in _SAFETY_FLAGS),
              "invalid or stale synthetic credit evidence")
        _need(q["observed_at"] >= state["credit_at"], "replayed synthetic credit evidence")
        if q["observed_at"] == state["credit_at"] and seal != state["credit_seal"]:
            state["breached"] = True
            raise BudgetDenied("contradictory credit evidence; breaker engaged")
        state["credit_at"], state["credit_seal"] = q["observed_at"], seal
        prior = state["floor"]
        state["floor"] = q["remaining_micros"] if prior is None else min(prior, q["remaining_micros"])
        if not all(q[f] is True for f in _SAFETY_FLAGS):
            state["breached"] = True
            raise BudgetDenied("synthetic financial safeguards revoked; breaker engaged")
        _need(self._policy.expires_at-now >= max(MIN_EXPIRY_HEADROOM, deadline+60)
              and q["price_valid_until"]-now >= deadline+60,
              "fixture grant or price window expiring")
        return q

    @staticmethod
    def _ceiling(state):
        return min(INITIATIVE_CAP, max(0, state["floor"]-SAFETY_RESERVE))

    def reserve(self, req, evidence):
        """Record a conservative integer-cost fixture hold, not send permission."""
        def op(state, now):
            request = _validate_request(req, self._policy)
            q = self._credit(state, now, evidence, req.deadline_seconds)
            _need(req.key not in state["rows"] and len(state["rows"]) < _MAX_ROWS,
                  "duplicate reservation or fixture capacity exhausted")
            bound = text_cost_bound(req.input_tokens, req.output_tokens,
                                    q["input_price"], q["output_price"])
            _need(_totals(state)+bound <= self._ceiling(state) and
                  _totals(state, req.category)+bound <= CATEGORY_CAPS[req.category],
                  "insufficient fixture credit or category allowance")
            state["rows"][req.key] = {
                "request": request, "held": bound, "state": "reserved",
                "input_price": q["input_price"], "output_price": q["output_price"],
                "reserved_at": now,
            }
            return bound
        return self._transaction(op)

    def claim(self, req, evidence):
        """Durably consume the synthetic dispatch transition exactly once."""
        def op(state, now):
            request = _validate_request(req, self._policy)
            q = self._credit(state, now, evidence, req.deadline_seconds)
            row = state["rows"].get(req.key)
            _need(row is not None and row["state"] == "reserved"
                  and row["request"] == request,
                  "fixture request mismatch or dispatch already consumed")
            _need((row["input_price"], row["output_price"]) ==
                  (q["input_price"], q["output_price"]),
                  "fixture pricing changed; no automatic reprice")
            _need(_totals(state) <= self._ceiling(state) and
                  _totals(state, req.category) <= CATEGORY_CAPS[req.category],
                  "refreshed fixture allowance inadequate")
            token = "fixture-dispatch-" + uuid.uuid4().hex
            row.update(state="dispatched", dispatch_token=token, dispatched_at=now,
                       finish_by=now+req.deadline_seconds)
            return token
        return self._transaction(op)

    def cancel_unclaimed(self, key):
        def op(state, _now):
            _need(_match(_ID, key), "invalid fixture reservation key")
            row = state["rows"].get(key)
            _need(row is not None and row["state"] in ("reserved", "cancelled"),
                  "claimed or unknown fixture hold cannot be released")
            row["state"] = "cancelled"
        self._transaction(op)

    def settle(self, evidence):
        """Reconcile only a signed, exact synthetic dispatch receipt.

        Unknown dispatched holds survive crashes and expiry. Confirmed
        overages/contradictions are retained and block all new admission.
        """
        def op(state, now):
            r, seal = _verify(self._key, evidence, "settlement", _RECEIPT_FIELDS)
            _need(r["scope"] == self._policy.digest() and _match(_ID, r["key"])
                  and _match(_FIXTURE_ID, r["dispatch_token"])
                  and _match(_HEX, r["payload_sha256"]) and
                  _match(_FIXTURE_ID, r["provider_receipt_id"]) and _match(_HEX, r["source_sha256"])
                  and _integer(r["observed_at"], 0, _MAX_TIME)
                  and _integer(r["actual_micros"], 0, _MAX_MONEY)
                  and ((r["outcome"] == "billed" and r["actual_micros"] > 0) or
                       (r["outcome"] == "not_billed" and r["actual_micros"] == 0)),
                  "invalid synthetic settlement scope or fields")
            row = state["rows"].get(r["key"])
            _need(row is not None and row["state"] in ("dispatched", "settled") and
                  r["dispatch_token"] == row["dispatch_token"] and
                  r["payload_sha256"] == row["request"]["payload_sha256"],
                  "synthetic settlement does not match a claimed request")
            if row["state"] == "settled" and row["receipt_seal"] == seal:
                _need(not row.get("disputed", False) and row["actual"] <= row["held"],
                      "synthetic settlement remains disputed or over reservation")
                return
            _need(row["dispatched_at"] <= r["observed_at"] <= now and
                  now-r["observed_at"] <= MAX_EVIDENCE_AGE,
                  "synthetic settlement stale or out of order")
            rid = r["provider_receipt_id"]
            existing = state["receipts"].get(rid)
            if existing is not None and existing != r["key"]:
                state["breached"] = True
                raise BudgetDenied("synthetic provider receipt reused; breaker engaged")
            if existing is None and len(state["receipts"]) >= _MAX_RECEIPTS:
                state["breached"] = True
                raise BudgetDenied("fixture receipt capacity exhausted; breaker engaged")
            state["receipts"][rid] = r["key"]
            if row["state"] == "settled":
                row["actual"] = max(row["actual"], r["actual_micros"])
                row["disputed"] = True
                state["breached"] = True
                raise BudgetDenied("contradictory synthetic settlement; breaker engaged")
            row.update(state="settled", actual=r["actual_micros"], receipt_seal=seal)
            if row["actual"] > row["held"]:
                state["breached"] = True
                raise BudgetDenied("synthetic charge exceeded hold; breaker engaged")
        self._transaction(op)
