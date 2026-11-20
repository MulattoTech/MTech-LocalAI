"""SAT-B01m2f-f-c — opt-in strict Unix lease-lock candidate, not deployed.

This module intentionally does *not* replace the installed OpenHands lease
implementation, does not alter the running agent server, and does not
authorize running a user model or SDK tool.

Both underlying lease record and lock path require a private, owned,
non-symlink POSIX directory. The fixed lock path must remain the same
inode *while* its kernel flock is held. No fallback to a soft/existence
lock is permitted. This protects cooperative participants in the fixture,
NOT arbitrary uncooperative path replacements or distributed filesystems.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import stat
import time
from typing import Iterator

from filelock import UnixFileLock
from openhands.agent_server.conversation_lease import (
    ConversationLeaseHeldError,
    ConversationOwnershipLostError,
    LeaseClaim,
)
from fail_closed_atomic_lease import (
    FailClosedConversationLease,
    UnsafeLeaseRecordError,
)

LOCK_WAIT_SECONDS = 2.0
LOCK_MODE = 0o600

class UnsafeLeaseLockError(RuntimeError):
    """Native lease lock cannot be safely opened or kept stable."""

def _owned_private_dir(path: Path) -> os.stat_result:
    if (os.name != "posix" or not hasattr(os, "O_NOFOLLOW")
            or not hasattr(os, "geteuid")):
        raise UnsafeLeaseLockError("POSIX_NATIVE_FLOCK_REQUIRED")
    try:
        info = path.lstat()
    except OSError as exc:
        raise UnsafeLeaseLockError("LEASE_LOCK_DIR_MISSING") from exc
    if (not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) & 0o022):
        raise UnsafeLeaseLockError("LEASE_LOCK_DIR_UNSAFE")
    return info

def _lock_stat(path: Path) -> os.stat_result | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) & 0o022):
        raise UnsafeLeaseLockError("LEASE_LOCK_PATH_UNSAFE")
    return info

def _same_inode(a: os.stat_result, b: os.stat_result) -> bool:
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)

class StrictNativeLockConversationLease(FailClosedConversationLease):
    """Fixture-scoped subclass retaining source-pinned lease semantics.

    Reimplements only the installed claim/renew/guard/release's FileLock
    wrapper so all four methods use a strict, identity-checked Unix flock.
    The original FileLock is never monkeypatched globally.
    """

    @contextmanager
    def _strict_lock(self) -> Iterator[None]:
        directory = self._lock_path.parent
        _owned_private_dir(directory)
        before = _lock_stat(self._lock_path)
        lock = UnixFileLock(
            str(self._lock_path),
            timeout=LOCK_WAIT_SECONDS,
            mode=LOCK_MODE,
            fallback_to_soft=False,
            preserve_lock_file=True,
            close_error_policy="raise",
        )
        with lock:
            # The installed source pins the real descriptor implementation
            # and its context name. Refuse if this private field changes.
            fd = lock._context.lock_file_fd
            if type(fd) is not int or fd < 0:
                raise UnsafeLeaseLockError("KERNEL_LOCK_DESCRIPTOR_UNAVAILABLE")
            held = os.fstat(fd)
            current = _lock_stat(self._lock_path)
            if (current is None
                    or not stat.S_ISREG(held.st_mode)
                    or held.st_nlink != 1
                    or held.st_uid != os.geteuid()
                    or stat.S_IMODE(held.st_mode) != LOCK_MODE
                    or not _same_inode(held, current)
                    or (before is not None and not _same_inode(before, held))):
                raise UnsafeLeaseLockError("LOCK_INODE_CHANGED_ON_ACQUIRE")
            _owned_private_dir(directory)
            try:
                yield
            finally:
                # A noncooperating process may unlink/replace a locked inode.
                # Detect observed replacement. This check cannot fence an
                # instantaneous replacement *after* the check and cannot
                # make distributed filesystems safe.
                end = _lock_stat(self._lock_path)
                if end is None or not _same_inode(end, held):
                    raise UnsafeLeaseLockError("LOCK_INODE_REPLACED_WHILE_HELD")
                _owned_private_dir(directory)

    def claim(self) -> LeaseClaim:
        # Never make a hostile or world-writable parent trusted by creating
        # child state inside it. Test fixtures create owned dirs explicitly.
        _owned_private_dir(self._conversation_dir)
        with self._strict_lock():
            now = time.time()
            payload = self._read_payload()
            if payload is not None:
                current_owner = payload["owner_instance_id"]
                generation = payload["generation"]
                expires_at = payload["expires_at"]
                same_owner = current_owner == self._owner_instance_id
                if (not same_owner and expires_at > now
                        and not self._owner_is_dead(payload)):
                    raise ConversationLeaseHeldError(
                        conversation_dir=self._conversation_dir,
                        owner_instance_id=current_owner,
                        expires_at=expires_at,
                    )
                next_generation = generation if same_owner else generation + 1
                takeover = not same_owner
            else:
                next_generation = 1
                takeover = False
            if not (1 <= next_generation < (1 << 63)):
                raise UnsafeLeaseRecordError("LEASE_GENERATION_OVERFLOW")
            self._write_payload(
                generation=next_generation,
                expires_at=now + self._ttl_seconds,
            )
            return LeaseClaim(generation=next_generation, takeover=takeover)

    def renew(self, generation: int) -> None:
        with self._strict_lock():
            self._assert_owner_locked(generation)
            self._write_payload(
                generation=generation,
                expires_at=time.time() + self._ttl_seconds,
            )

    @contextmanager
    def guarded_write(self, generation: int) -> Iterator[None]:
        with self._strict_lock():
            self._assert_owner_locked(generation)
            yield

    def release(self, generation: int) -> None:
        with self._strict_lock():
            payload = self._read_payload()
            if payload is None:
                return
            if (payload["owner_instance_id"] != self._owner_instance_id
                    or payload["generation"] != generation):
                return
            self._lease_path.unlink(missing_ok=True)
