"""SAT-B01m2f-f-k — opt-in, non-executing session integrity/time candidate.

Security model: ONLY a separate trusted authority may hold the 256-bit MAC
key and latest anchor. A signed snapshot is untrusted input. The trusted
anchor must be stored and updated atomically outside the backend's write
domain; this module does NOT implement that service, durable anchor storage,
cross-host trust, key rotation, clock attestation, or a production action
router. Recreating a "fresh" authority from an existing ledger is unsafe.

This is a pure fixture. It never enables terminal actions or inference.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, replace
import hashlib
import hmac
import json
import secrets

import deny_only_session_store as legacy

DOMAIN = b"SAT-B01m2f-f-k|DENY-ONLY-SNAPSHOT|v1\x00"
SCHEMA = 1
PINNED_LEGACY_SHA256 = "d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96"
MAX_BYTES = 65536
TIME_MIN = 1700000000000
TIME_MAX = 4000000000000


class AdmissionRefused(RuntimeError):
    """Fail closed; never substitute a new authority on malformed state."""


def require(condition: bool, code: str) -> None:
    if not condition:
        raise AdmissionRefused(code)


def exact_hex(value: object, size: int) -> bool:
    return (
        type(value) is str and len(value) == size
        and all(ch in "0123456789abcdef" for ch in value)
    )


def valid_time(value: object) -> bool:
    return type(value) is int and TIME_MIN <= value < TIME_MAX


def canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value, sort_keys=True, ensure_ascii=True,
            separators=(",", ":"), allow_nan=False
        ).encode("ascii")
    except (ValueError, TypeError) as exc:
        raise AdmissionRefused("INVALID_CANONICAL_DOCUMENT") from exc


def raw_snapshot(raw: bytes) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES,
            "SNAPSHOT_LENGTH_REFUSED")
    try:
        obj = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=legacy.strict_pairs,
            parse_constant=legacy.refuse_constant,
        )
    except legacy.UnsafeSessionLedger as exc:
        raise AdmissionRefused(str(exc)) from exc
    except (UnicodeError, ValueError, TypeError) as exc:
        raise AdmissionRefused("UNTRUSTED_JSON_REFUSED") from exc
    require(type(obj) is dict, "SNAPSHOT_NOT_OBJECT")
    return obj


def public_digest(envelope: dict) -> str:
    return hashlib.sha256(canonical(envelope)).hexdigest()


@dataclass(frozen=True)
class TrustedAnchor:
    """Caller-owned, **externally protected** state; not a backend record."""
    generation: int
    snapshot_sha256: str
    highwater_ms: int
    expired_ids: tuple[str, ...]
    revoked_ids: tuple[str, ...]

    def check(self) -> None:
        require(
            type(self.generation) is int and 1 <= self.generation <= 1024
            and exact_hex(self.snapshot_sha256, 64)
            and valid_time(self.highwater_ms)
            and type(self.expired_ids) is tuple
            and type(self.revoked_ids) is tuple
            and all(exact_hex(s, 32) for s in self.expired_ids + self.revoked_ids)
            and len(self.expired_ids) <= legacy.MAX_SESSIONS
            and len(self.revoked_ids) <= legacy.MAX_SESSIONS
            and len(set(self.expired_ids)) == len(self.expired_ids)
            and len(set(self.revoked_ids)) == len(self.revoked_ids),
            "TRUSTED_ANCHOR_FORMAT_REFUSED",
        )


class DenyOnlyAuthority:
    """Pure authority; the key and anchor MUST remain outside backend access."""

    def __init__(self, key: bytes, anchor: TrustedAnchor):
        require(type(key) is bytes and len(key) == 32,
                "INDEPENDENT_256_BIT_KEY_REQUIRED")
        require(type(anchor) is TrustedAnchor, "TRUSTED_ANCHOR_REQUIRED")
        anchor.check()
        self._key = key
        self._anchor = anchor

    @property
    def anchor(self) -> TrustedAnchor:
        return self._anchor

    def _tag(self, generation: int, payload: dict) -> str:
        require(type(generation) is int and 1 <= generation <= 1024,
                "GENERATION_INVALID")
        body = {
            "schema": SCHEMA, "generation": generation,
            "source_sha256": PINNED_LEGACY_SHA256,
            "payload": payload,
        }
        return hmac.new(self._key, DOMAIN + canonical(body),
                        hashlib.sha256).hexdigest()

    def _seal(self, payload: dict, generation: int) -> dict:
        legacy.validate(payload)
        envelope = {
            "schema": SCHEMA, "generation": generation,
            "source_sha256": PINNED_LEGACY_SHA256,
            "payload": deepcopy(payload),
            "mac": self._tag(generation, payload),
        }
        require(len(canonical(envelope)) <= MAX_BYTES,
                "SEALED_LEDGER_EXCEEDS_BUDGET")
        return envelope

    @classmethod
    def fresh(cls, key: bytes, state: dict, observed_ms: int):
        """Fixture-only initial enrollment. NEVER call on existing storage."""
        require(valid_time(observed_ms), "INITIAL_TRUSTED_TIME_REQUIRED")
        legacy.validate(state)
        # First-boot-only synthetic enrollment. A prior signed state is not
        # silently rebound to a new key or trusted anchor.
        require(
            state["boot_count"] == 1 and len(state["audit"]) == 2
            and [e["event"] for e in state["audit"]][0] == "BOOT"
            and state["audit"][1]["event"] in ("ISSUED", "ISSUED_SHORT")
            and len(state["sessions"]) == len(state["used_nonce_hashes"]) == 1,
            "NOT_FRESH_SYNTHETIC_ENROLLMENT",
        )
        anchor = TrustedAnchor(
            1, "0" * 64, observed_ms,
            tuple(sorted(sid for sid, item in state["sessions"].items()
                         if observed_ms >= item["expires_at_ms"])),
            tuple(sorted(sid for sid, item in state["sessions"].items()
                         if item["revoked"])),
        )
        authority = cls(key, anchor)
        snapshot = authority._seal(state, 1)
        authority._anchor = replace(anchor, snapshot_sha256=public_digest(snapshot))
        return authority, snapshot

    @classmethod
    def restore(cls, key: bytes, anchor: TrustedAnchor | None):
        """Restores ONLY with an independently trusted, retained anchor."""
        require(anchor is not None, "MISSING_TRUSTED_ANCHOR_REFUSED")
        return cls(key, anchor)

    def verify(self, envelope: object) -> dict:
        require(
            type(envelope) is dict
            and set(envelope) == {
                "schema", "generation", "source_sha256", "payload", "mac"
            },
            "SEALED_LEDGER_SCHEMA_REFUSED",
        )
        require(
            type(envelope["schema"]) is int and envelope["schema"] == SCHEMA
            and type(envelope["generation"]) is int
            and envelope["source_sha256"] == PINNED_LEGACY_SHA256
            and exact_hex(envelope["mac"], 64)
            and type(envelope["payload"]) is dict,
            "SEALED_LEDGER_FIELD_REFUSED",
        )
        raw = canonical(envelope)
        require(len(raw) <= MAX_BYTES, "SEALED_LEDGER_SIZE_REFUSED")
        state = deepcopy(envelope["payload"])
        try:
            legacy.validate(state)
        except legacy.UnsafeSessionLedger as exc:
            raise AdmissionRefused("ORIGINAL_LEDGER_VALIDATION_REFUSED") from exc
        expected_tag = self._tag(envelope["generation"], state)
        require(
            hmac.compare_digest(expected_tag, envelope["mac"]),
            "SNAPSHOT_HMAC_REFUSED",
        )
        require(
            envelope["generation"] == self._anchor.generation
            and hmac.compare_digest(
                public_digest(envelope), self._anchor.snapshot_sha256
            ),
            "TRUSTED_ANCHOR_REPLAY_OR_REPLACEMENT_REFUSED",
        )
        return state

    def status(self, envelope: dict, session_id: str, token: str,
               observed_ms: int) -> dict:
        """Always deny-only; refuse backwards observations and latch expiry."""
        state = self.verify(envelope)
        require(valid_time(observed_ms), "TIME_OBSERVATION_INVALID")
        require(observed_ms >= self._anchor.highwater_ms,
                "CLOCK_ROLLBACK_REFUSED")
        record = state["sessions"].get(session_id) if exact_hex(session_id, 32) else None
        if (
            record is None or not exact_hex(token, 64)
            or not secrets.compare_digest(
                legacy.digest(token), record["token_hash"]
            )
        ):
            return {"status": "AUTH_REFUSED", "actions_allowed": False}
        expired = set(self._anchor.expired_ids)
        revoked = set(self._anchor.revoked_ids)
        expired.update(sid for sid, item in state["sessions"].items()
                       if observed_ms >= item["expires_at_ms"])
        revoked.update(sid for sid, item in state["sessions"].items()
                       if item["revoked"])
        self._anchor = replace(
            self._anchor, highwater_ms=observed_ms,
            expired_ids=tuple(sorted(expired)),
            revoked_ids=tuple(sorted(revoked)),
        )
        if session_id in revoked:
            label = "SESSION_REVOKED"
        elif session_id in expired:
            label = "SESSION_EXPIRED"
        else:
            label = "ACTIVE_DENY_ALL_ACTIONS"
        return {"status": label, "actions_allowed": False}

    def revoke(self, envelope: dict, session_id: str, token: str,
               observed_ms: int) -> tuple[dict, dict]:
        """Authenticated synthetic revocation with a new signed generation."""
        state = self.verify(envelope)
        require(valid_time(observed_ms), "TIME_OBSERVATION_INVALID")
        require(observed_ms >= self._anchor.highwater_ms,
                "CLOCK_ROLLBACK_REFUSED")
        record = state["sessions"].get(session_id) if exact_hex(session_id, 32) else None
        require(
            record is not None and exact_hex(token, 64)
            and secrets.compare_digest(legacy.digest(token), record["token_hash"]),
            "REVOCATION_AUTH_REFUSED",
        )
        require(self._anchor.generation < 1024,
                "GENERATION_CAPACITY_REFUSED")
        record["revoked"] = True
        prev = state["audit"][-1]["hash"]
        event = {"seq": len(state["audit"]) + 1,
                 "event": "REVOKED", "time_ms": observed_ms, "prev": prev}
        event["hash"] = hashlib.sha256(legacy.canonical(event)).hexdigest()
        state["audit"].append(event)
        next_snapshot = self._seal(state, self._anchor.generation + 1)
        expired = set(self._anchor.expired_ids)
        expired.update(sid for sid, item in state["sessions"].items()
                       if observed_ms >= item["expires_at_ms"])
        revoked = set(self._anchor.revoked_ids)
        revoked.add(session_id)
        self._anchor = TrustedAnchor(
            self._anchor.generation + 1,
            public_digest(next_snapshot),
            observed_ms,
            tuple(sorted(expired)),
            tuple(sorted(revoked)),
        )
        return next_snapshot, {
            "status": "SESSION_REVOKED", "actions_allowed": False,
            "generation": self._anchor.generation,
        }
