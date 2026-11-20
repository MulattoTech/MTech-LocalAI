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
import secrets
import stat

from openhands.agent_server.conversation_lease import ConversationLease, _current_host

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
        # This fixture candidate requires POSIX openat-style protection.
        # Returning None on a platform lacking O_NOFOLLOW would reintroduce
        # an unsafe symlink race, so refuse the whole operation instead.
        if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "geteuid"):
            raise UnsafeLeaseRecordError("SECURE_LEASE_READ_REQUIRES_POSIX")
        path = self._lease_path
        try:
            parent_info = path.parent.lstat()
        except OSError as exc:
            raise UnsafeLeaseRecordError("LEASE_PARENT_UNREADABLE") from exc
        if (not stat.S_ISDIR(parent_info.st_mode)
                or parent_info.st_uid != os.geteuid()
                or stat.S_IMODE(parent_info.st_mode) & 0o022):
            raise UnsafeLeaseRecordError("LEASE_PARENT_IDENTITY_UNSAFE")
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
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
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

    def _write_payload(self, *, generation: int, expires_at: float) -> None:
        """Write without following a predictable temporary-file symlink.

        This is only a fixture candidate. The inherited FileLock guards
        cooperating owners; it does not fence arbitrary noncooperating
        processes or provide cross-host distributed consensus.
        """
        if (os.name != "posix" or not hasattr(os, "O_NOFOLLOW")
                or not hasattr(os, "O_DIRECTORY")):
            raise UnsafeLeaseRecordError("SECURE_LEASE_WRITE_REQUIRES_POSIX")
        parent = self._lease_path.parent
        try:
            parent_info = parent.lstat()
        except OSError as exc:
            raise UnsafeLeaseRecordError("LEASE_PARENT_UNREADABLE") from exc
        if (not stat.S_ISDIR(parent_info.st_mode)
                or parent_info.st_uid != os.geteuid()
                or (stat.S_IMODE(parent_info.st_mode) & 0o022)):
            raise UnsafeLeaseRecordError("LEASE_PARENT_IDENTITY_UNSAFE")
        existing = None
        try:
            existing = self._lease_path.lstat()
        except FileNotFoundError:
            pass
        if existing is not None:
            # Reject existing invalid, unreadable or symlinked records before
            # even creating a temporary file, not merely at claim time.
            self._read_payload()
            if (not stat.S_ISREG(existing.st_mode)
                    or existing.st_nlink != 1
                    or existing.st_uid != os.geteuid()):
                raise UnsafeLeaseRecordError("LEASE_REPLACEMENT_TARGET_UNSAFE")
        payload = {
            "owner_instance_id": self._owner_instance_id,
            "generation": generation,
            "expires_at": expires_at,
            "owner_host": _current_host(),
            "owner_pid": os.getpid(),
        }
        _validate_lease_payload(payload)
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode("utf-8")
        if not (2 <= len(encoded) <= MAX_LEASE_RECORD_BYTES):
            raise UnsafeLeaseRecordError("NEW_LEASE_RECORD_SIZE_UNSAFE")
        # A fixed owner_lease.tmp name is vulnerable to preplanted symlinks.
        # Exclude that filename entirely and use O_EXCL|O_NOFOLLOW under the
        # existing cooperative FileLock instead.
        temp = parent / ("." + self._lease_path.name + "."
                         + secrets.token_hex(16) + ".tmp")
        fd = None
        committed = False
        try:
            flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL
                     | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
            try:
                fd = os.open(temp, flags, 0o600)
            except OSError as exc:
                raise UnsafeLeaseRecordError("LEASE_TEMP_CREATE_FAILED") from exc
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_uid != os.geteuid()
                    or stat.S_IMODE(info.st_mode) != 0o600):
                raise UnsafeLeaseRecordError("LEASE_TEMP_FILE_IDENTITY_UNSAFE")
            cursor = 0
            while cursor < len(encoded):
                count = os.write(fd, encoded[cursor:])
                if count <= 0:
                    raise UnsafeLeaseRecordError("LEASE_TEMP_WRITE_FAILED")
                cursor += count
            os.fsync(fd)
            os.close(fd)
            fd = None
            try:
                current = self._lease_path.lstat()
            except FileNotFoundError:
                current = None
            if (existing is None) != (current is None):
                raise UnsafeLeaseRecordError("LEASE_REPLACEMENT_TARGET_CHANGED")
            if existing is not None and current is not None:
                if (existing.st_dev != current.st_dev
                        or existing.st_ino != current.st_ino
                        or not stat.S_ISREG(current.st_mode)
                        or current.st_nlink != 1):
                    raise UnsafeLeaseRecordError("LEASE_TARGET_REPLACED")
            os.replace(temp, self._lease_path)
            committed = True
            # Ensure that a completed rename is durable in this owned POSIX
            # directory. A disk error is a failure, never a success claim.
            dirfd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY
                            | os.O_NOFOLLOW)
            try:
                os.fsync(dirfd)
            finally:
                os.close(dirfd)
        finally:
            if fd is not None:
                os.close(fd)
            if not committed:
                try:
                    if temp.is_file() and not temp.is_symlink():
                        temp.unlink()
                except OSError:
                    pass
