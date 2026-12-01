"""Fixture-scoped fail-closed lease parser candidate for Satelligence.

Not installed in OpenHands or production. Holds the original FileLock via the
inherited ConversationLease.claim/renew/release/guarded_write methods. Rejects
an existing malformed, unsafe or unreadable record instead of interpreting it
as an absent lease. This is NOT a distributed consensus or cross-host lock.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import stat

from openhands.agent_server.conversation_lease import ConversationLease

MAX_LEASE_RECORD_BYTES = 4096
MAX_OWNER_ID_CHARS = 160
MAX_HOST_CHARS = 256

class UnsafeLeaseRecordError(RuntimeError):
    """Existing lease record is invalid; refuse ownership mutation."""

def _reject_constant(_: str) -> None:
    raise UnsafeLeaseRecordError("NONFINITE_JSON_CONSTANT")

def _reject_duplicate_keys(items: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in items:
        if key in result:
            raise UnsafeLeaseRecordError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result

def _validate_lease_payload(raw: object) -> dict[str, object]:
    if type(raw) is not dict:
        raise UnsafeLeaseRecordError("NON_OBJECT_RECORD")
    mandatory = {"owner_instance_id", "generation", "expires_at"}
    permitted = mandatory | {"owner_host", "owner_pid"}
    if mandatory - set(raw) or set(raw) - permitted:
        raise UnsafeLeaseRecordError("LEASE_RECORD_FIELDS_INVALID")
    owner = raw["owner_instance_id"]
    generation = raw["generation"]
    expiry = raw["expires_at"]
    if type(owner) is not str or not (1 <= len(owner) <= MAX_OWNER_ID_CHARS):
        raise UnsafeLeaseRecordError("OWNER_ID_INVALID")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in owner):
        raise UnsafeLeaseRecordError("OWNER_ID_CONTROL_CHAR")
    if type(generation) is not int or generation < 1 or generation >= (1 << 63):
        raise UnsafeLeaseRecordError("GENERATION_INVALID")
    if type(expiry) not in (int, float) or not math.isfinite(expiry) or expiry <= 0:
        raise UnsafeLeaseRecordError("EXPIRY_INVALID")
    if "owner_host" in raw:
        host = raw["owner_host"]
        if type(host) is not str or len(host) > MAX_HOST_CHARS:
            raise UnsafeLeaseRecordError("HOST_ID_INVALID")
    if "owner_pid" in raw:
        pid = raw["owner_pid"]
        if type(pid) is not int or not (1 <= pid < (1 << 31)):
            raise UnsafeLeaseRecordError("OWNER_PID_INVALID")
    return dict(raw)

class FailClosedConversationLease(ConversationLease):
    """Opt-in candidate; actual OpenHands runtime still uses original class.

    Inherited claim() acquires FileLock before this override reads the record;
    the same implementation applies to renew(), guarded_write(), and release().
    Only a genuinely *absent* record returns None. Any existing invalid record
    raises UnsafeLeaseRecordError without replacing or deleting that record.
    """

    def _read_payload(self) -> dict[str, object] | None:
        path = self._lease_path
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.geteuid()
                or info.st_size < 2 or info.st_size > MAX_LEASE_RECORD_BYTES):
            raise UnsafeLeaseRecordError("LEASE_RECORD_IDENTITY_UNSAFE")
        # No-follow descriptor confines this read to the verified regular
        # lease, rather than following symlinks or racing with replacements.
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
        try:
            fd = os.open(path, flags)
        except OSError as exc:
            raise UnsafeLeaseRecordError("LEASE_RECORD_UNREADABLE") from exc
        try:
            inside = os.fstat(fd)
            if (inside.st_dev != info.st_dev or inside.st_ino != info.st_ino
                    or inside.st_nlink != 1 or inside.st_uid != os.geteuid()
                    or not stat.S_ISREG(inside.st_mode)):
                raise UnsafeLeaseRecordError("LEASE_RECORD_REPLACED")
            data = os.read(fd, MAX_LEASE_RECORD_BYTES + 1)
            if len(data) != info.st_size or len(data) > MAX_LEASE_RECORD_BYTES:
                raise UnsafeLeaseRecordError("LEASE_RECORD_SIZE_CHANGED")
        finally:
            os.close(fd)
        try:
            decoded = json.loads(data.decode("utf-8"), parse_constant=_reject_constant,
                                 object_pairs_hook=_reject_duplicate_keys)
        except (UnicodeError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise UnsafeLeaseRecordError("MALFORMED_LEASE_JSON") from exc
        return _validate_lease_payload(decoded)
