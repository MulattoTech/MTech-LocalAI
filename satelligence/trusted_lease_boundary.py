"""SAT-B01m2f-f-d — opt-in, fixture-only trusted lease directory preflight.

Qualifies POSIX UID/mode and inode identity in a source-controlled fixture.
Does NOT defend against hostile same-UID processes, bind-mount replacement,
host root, arbitrary external writers, or distributed filesystem behavior.
Does not alter installed OpenHands or deploy a production policy.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import stat

ROOT = Path("/tmp/sat-b01m2f-f-d")
PRIVATE = ROOT / "controller"
CONVERSATION = PRIVATE / "owned-conversation"
LOCK_NAME = ".owner_lease.lock"
LEASE_NAME = "owner_lease.json"

class UntrustedDirectoryError(RuntimeError):
    """The owned lease path cannot be qualified for this fixture."""

@dataclass(frozen=True)
class DirectoryReceipt:
    path: str
    uid: int
    gid: int
    dev: int
    inode: int
    mode: int

def _require(condition: bool, code: str) -> None:
    if not condition:
        raise UntrustedDirectoryError(code)

def _open_checked_directory(path: Path, *, owner_uid: int, owner_gid: int) -> DirectoryReceipt:
    _require(os.name == "posix" and hasattr(os, "O_NOFOLLOW")
             and hasattr(os, "O_DIRECTORY") and hasattr(os, "geteuid"),
             "POSIX_DIRFD_REQUIRED")
    _require(path.is_absolute() and path in (ROOT, PRIVATE, CONVERSATION),
             "FIXED_BOUNDARY_PATH_ONLY")
    # Both the pathname and held directory descriptor must identify the same
    # owned, private directory. No Path.resolve() or following symlinks.
    try:
        before = path.lstat()
    except OSError as exc:
        raise UntrustedDirectoryError("DIRECTORY_NOT_PRESENT") from exc
    _require(stat.S_ISDIR(before.st_mode)
             and (before.st_uid, before.st_gid) == (owner_uid, owner_gid)
             and stat.S_IMODE(before.st_mode) == 0o700,
             "DIRECTORY_IDENTITY_OR_MODE_UNSAFE")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise UntrustedDirectoryError("DIRECTORY_NOFOLLOW_OPEN_FAILED") from exc
    try:
        held = os.fstat(fd)
        after = path.lstat()
        _require(stat.S_ISDIR(held.st_mode)
                 and stat.S_ISDIR(after.st_mode)
                 and (held.st_dev, held.st_ino)==(before.st_dev,before.st_ino)
                 and (held.st_dev, held.st_ino)==(after.st_dev,after.st_ino)
                 and (held.st_uid,held.st_gid)==(owner_uid,owner_gid)
                 and stat.S_IMODE(held.st_mode)==0o700,
                 "DIRECTORY_REPLACED_DURING_CHECK")
        return DirectoryReceipt(str(path),owner_uid,owner_gid,
                                held.st_dev,held.st_ino,0o700)
    finally:
        os.close(fd)

def verify_private_boundary(*, owner_uid: int = 10001,
                            owner_gid: int = 10001,
                            require_lock: bool = False) -> dict[str, object]:
    """Bounded fixture preflight, not a persistent transactional lock.

    The caller remains responsible for excluding untrusted same-UID writers.
    A successful preflight cannot prevent later pathname replacement.
    """
    _require(type(owner_uid) is int and type(owner_gid) is int
             and owner_uid==owner_gid==10001 and os.geteuid()==owner_uid,
             "CONTROLLER_IDENTITY_UNQUALIFIED")
    try:
        tmp=Path("/tmp").lstat()
    except OSError as exc:
        raise UntrustedDirectoryError("TMP_ROOT_UNAVAILABLE") from exc
    _require(stat.S_ISDIR(tmp.st_mode)
             and tmp.st_uid==0
             and stat.S_IMODE(tmp.st_mode)==0o1777,
             "TMP_ANCESTOR_NOT_STICKY_ROOT_OWNED")
    verified=[
        _open_checked_directory(path,owner_uid=owner_uid,owner_gid=owner_gid)
        for path in (ROOT,PRIVATE,CONVERSATION)
    ]
    lock_path=CONVERSATION/LOCK_NAME
    lease_path=CONVERSATION/LEASE_NAME
    if require_lock:
        try:
            meta=lock_path.lstat()
        except OSError as exc:
            raise UntrustedDirectoryError("LOCK_MISSING") from exc
        _require(stat.S_ISREG(meta.st_mode)
                 and meta.st_nlink==1
                 and (meta.st_uid,meta.st_gid)==(owner_uid,owner_gid)
                 and stat.S_IMODE(meta.st_mode)==0o600,
                 "LOCK_IDENTITY_OR_MODE_UNSAFE")
        try:
            fd=os.open(lock_path,os.O_RDONLY|os.O_NOFOLLOW|
                       getattr(os,"O_CLOEXEC",0))
        except OSError as exc:
            raise UntrustedDirectoryError("LOCK_NOFOLLOW_OPEN_FAILED") from exc
        try:
            handle=os.fstat(fd)
            new_meta=lock_path.lstat()
            _require((handle.st_dev,handle.st_ino)==(meta.st_dev,meta.st_ino)
                     and (handle.st_dev,handle.st_ino)==(new_meta.st_dev,new_meta.st_ino)
                     and handle.st_uid==owner_uid and stat.S_ISREG(handle.st_mode),
                     "LOCK_REPLACED_DURING_CHECK")
        finally:
            os.close(fd)
    else:
        # Fresh fixture must have no preexisting owner lock or record.
        _require(not lock_path.exists() and not lock_path.is_symlink()
                 and not lease_path.exists() and not lease_path.is_symlink(),
                 "FRESH_LEASE_STATE_NOT_EMPTY")
    return {
        "root_uid":owner_uid,
        "root_gid":owner_gid,
        "trusted_private_mode":0o700,
        "root_inodes_verified":len(verified),
        "lock_required":bool(require_lock),
        "lock_regular_nofollow_if_present":bool(require_lock),
        "trusted_ancestor_is_root_owned_sticky_tmp":True,
        "untrusted_other_UID_excluded_by_POSIX_DAC":True,
        "untrusted_same_UID_excluded":False,
        "noncooperating_path_replacement_prevented":False,
        "cross_host_or_NFS_qualified":False,
    }
