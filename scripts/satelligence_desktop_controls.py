"""Fixed host-only Qt controls worker (Slice 13B).

No generic dispatch or model access. Native service owns approval, scope,
source turn and the startup profile. Existing Python components retain
their own admission and integrity checks. This is not an OS sandbox.
"""
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import os
import re
import sys

_MAX_INPUT = 65536
_MAX_OUTPUT = 32768
_ID = re.compile(r"[A-Za-z0-9_-]{1,96}", re.ASCII)
_SHA = re.compile(r"[0-9a-f]{64}", re.ASCII)
_ROOT = Path(__file__).resolve().parent


def require(condition):
    if not condition:
        raise ValueError("local controls denied")


def fields(obj, names):
    return type(obj) is dict and set(obj) == set(names.split())


def ident(v):
    return type(v) is str and _ID.fullmatch(v) is not None


def digest(v):
    return type(v) is str and _SHA.fullmatch(v) is not None


def pairs(items):
    result = {}
    for k, v in items:
        require(k not in result)
        result[k] = v
    return result


def invalid_number(_):
    raise ValueError("invalid number")


def decode(raw):
    return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=pairs,
                      parse_constant=invalid_number)


def canonical(v):
    return json.dumps(v, ensure_ascii=True, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode("ascii")


def verify_module(name, pin):
    require(digest(pin))
    p = _ROOT / name
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 1048576)
    require(hashlib.sha256(p.read_bytes()).hexdigest() == pin)


def dispatch(q):
    require(fields(q, "workspace epoch operationId action args config root"))
    require(all(ident(q[k]) for k in ("workspace", "epoch", "operationId")))
    cfg = q["config"]
    require(fields(cfg, "workerSha256 memorySha256 bridgeSha256 memoryPath cli"))
    require(all(digest(cfg[k]) for k in ("workerSha256", "memorySha256", "bridgeSha256")))
    verify_module("satelligence_desktop_controls.py", cfg["workerSha256"])
    verify_module("satelligence_memory.py", cfg["memorySha256"])
    verify_module("satelligence_mterm_readonly.py", cfg["bridgeSha256"])
    require(type(q["root"]) is str and Path(q["root"]).is_absolute())
    root = Path(q["root"]).resolve(strict=True)
    # Imports from the reviewed sibling source only, after pin verification.
    sys.path.insert(0, str(_ROOT))
    from satelligence_mterm_readonly import Installation, ReadOnlyBridge
    from satelligence_memory import MemoryStore, MemorySession, CompletedTurn
    action, args = q["action"], q["args"]
    workspace, epoch = q["workspace"], q["epoch"]
    if action == "system.info":
        require(fields(args, "") and fields(cfg["cli"], "node node_sha256 install_root runtime_sha256"))
        cli = cfg["cli"]
        install = Installation(Path(cli["node"]), cli["node_sha256"],
                               Path(cli["install_root"]), cli["runtime_sha256"])
        bridge = ReadOnlyBridge(install, root, workspace, epoch, {}, timeout_seconds=15)
        try:
            p = bridge.propose("system.info", {})
            observed = bridge.execute(p, bridge.approve_from_host(p))
            require(observed["workspaceId"] == workspace and observed["sessionEpoch"] == epoch
                    and observed["tool"] == "system.info" and observed["status"] == "complete"
                    and observed["external_api_used"] is False)
            data = {"tool": "system.info", "bridgeRequestId": observed["requestId"],
                    "inventory": observed["data"]}
        finally:
            bridge.invalidate()
    else:
        require(type(cfg["memoryPath"]) is str)
        path = Path(cfg["memoryPath"])
        require(path.is_absolute() and path.parent.is_dir() and
                not path.parent.resolve().is_relative_to(root))
        if action == "memory-enable":
            require(fields(args, "days") and type(args["days"]) is int and 1 <= args["days"] <= 90)
            # Explicit enable is the only operation that may enroll a new DB.
            store = MemoryStore(path) if os.path.lexists(path) else MemoryStore.enroll(path)
            session = store.enable_from_host(workspace, args["days"])
            data = {"session": asdict(session), "days": args["days"]}
        else:
            require(type(args) is dict and fields(args.get("session"), "store_id workspace epoch")
                    and args["session"]["workspace"] == workspace)
            store = MemoryStore(path)
            session = MemorySession(**args["session"])
            if action == "memory-save":
                require(fields(args, "session turn") and fields(args["turn"],
                    "conversation_id turn_id user assistant provider model status"))
                rec = store.save_completed(session, CompletedTurn(**args["turn"]), retain=True)
                data = {"source": rec["source"], "sha256": rec["sha256"], "expiresAt": rec["expiresAt"]}
            elif action == "memory-search":
                require(fields(args, "session query"))
                data = store.search(session, args["query"], limit=3, max_bytes=8192)
            elif action == "memory-clear":
                require(fields(args, "session"))
                data = {"removed": store.disable_session_and_clear_from_host(session)}
            else:
                raise ValueError("unknown action")
    return {"workspaceId": workspace, "sessionEpoch": epoch, "operationId": q["operationId"],
            "action": action, "status": "complete", "external_api_used": False,
            "untrustedData": True, "data": data}


def main():
    try:
        require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
        raw = sys.stdin.buffer.read(_MAX_INPUT + 1)
        require(0 < len(raw) <= _MAX_INPUT)
        response = canonical(dispatch(decode(raw)))
        require(len(response) <= _MAX_OUTPUT)
        sys.stdout.buffer.write(response + b"\n")
        return 0
    except Exception:
        # No raw exceptions, paths, stored content or credential diagnostics.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
