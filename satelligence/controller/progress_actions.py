"""Pure, deliberately small action grammar for host-owned progress gates.

This module does not execute commands or establish filesystem safety. The caller
must additionally check the current milestone, exact task path allowlist, source
hashes, and symlink boundaries before approving an action. Unknown shell forms
are rejected rather than interpreted approximately.
"""
from __future__ import annotations

import math
from pathlib import PurePosixPath
import re
import shlex


WORKSPACE = "/projects/MTerm-CLI"
FOCUSED_TEST_ARGV = (
    "node", "--test", "--test-concurrency=1", "tests/npm-runtime.test.mjs",
)
FOCUSED_TEST_TAP_ARGV = (*FOCUSED_TEST_ARGV[:3], "--test-reporter=tap", FOCUSED_TEST_ARGV[3])
ROADMAP_PATH = "scripts/roadmap.mjs"


class ProgressViolation(ValueError):
    """The proposed operation cannot be classified within the reviewed grammar."""


def normalize_path(value):
    """Return a conservative workspace-relative file path, without filesystem IO."""
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise ProgressViolation("A bounded workspace file path is required")
    if value.startswith(WORKSPACE + "/"):
        value = value[len(WORKSPACE) + 1:]
    elif value.startswith("/"):
        raise ProgressViolation("Path is outside the authorized workspace")
    while value.startswith("./"):
        value = value[2:]
    parts = value.split("/")
    if (not parts or any(part in {"", ".", ".."} for part in parts)
            or any(part.casefold() == ".git" for part in parts)
            or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts)
            or any(part.startswith("-") for part in parts)
            or str(PurePosixPath(value)) != value):
        raise ProgressViolation("Path is not a normalized authorized file path")
    return value


def _positive_line(value):
    if type(value) is not int or value < 1:
        raise ProgressViolation("Inspection line numbers must be positive integers")
    return value


def _inspect(path, start=1, end=None):
    start = _positive_line(start)
    if end is not None and _positive_line(end) < start:
        raise ProgressViolation("Inspection range ends before it starts")
    return {"kind": "inspect", "path": normalize_path(path), "start": start, "end": end}


def _file_editor(action):
    command = action.get("command")
    path = normalize_path(action.get("path"))
    if command == "view":
        bounds = action.get("view_range")
        if bounds is None:
            return [_inspect(path)]
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ProgressViolation("View range must contain two line numbers")
        start, end = bounds
        if type(end) is not int:
            raise ProgressViolation("View range end must be an integer")
        return [_inspect(path, start, None if end == -1 else end)]
    if command in {"create", "str_replace", "insert"}:
        return [{"kind": "edit", "path": path, "command": command}]
    raise ProgressViolation("File editor command is outside the progress grammar")


def _terminal_tokens(command):
    if not isinstance(command, str) or not command.strip() or len(command) > 8192:
        raise ProgressViolation("A bounded terminal command is required")
    # Reject expansion and escaping even inside quotes. Path arguments have a
    # smaller alphabet, so accepting these forms would add no required behavior.
    if any(c in command for c in "\0\n\r$`\\"):
        raise ProgressViolation("Shell expansion, escaping and multiline commands are not approved")
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>()")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError as exc:
        raise ProgressViolation("Malformed terminal quoting") from exc
    if any(token != "&&" and any(c in token for c in ";&|<>()") for token in tokens):
        raise ProgressViolation("Shell operators are outside the progress grammar")
    if tokens[:1] == ["cd"]:
        if tokens[:3] != ["cd", WORKSPACE, "&&"]:
            raise ProgressViolation("Only the exact workspace cd prefix is approved")
        tokens = tokens[3:]
    if not tokens:
        raise ProgressViolation("Terminal command is empty after its workspace prefix")
    groups = [[]]
    for token in tokens:
        if token == "&&":
            if not groups[-1]:
                raise ProgressViolation("Empty shell command in chain")
            groups.append([])
        else:
            groups[-1].append(token)
    if not groups[-1]:
        raise ProgressViolation("Empty shell command in chain")
    return groups


def _roadmap(tokens):
    if len(tokens) < 3 or tokens[0] != "node" or normalize_path(tokens[1]) != ROADMAP_PATH:
        raise ProgressViolation("Unknown fixed node command")
    if tokens[2:] == ["--render"]:
        return {"kind": "roadmap", "phase": "render"}
    if tokens[2:] == ["--check"]:
        return {"kind": "roadmap", "phase": "check"}
    if (len(tokens) == 5 and tokens[2:4] == ["--review", "--change"]
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}", tokens[4])):
        return {"kind": "roadmap", "phase": "review", "change_id": tokens[4]}
    raise ProgressViolation("Roadmap arguments are outside the reviewed command grammar")


def _simple_terminal(tokens):
    if tokens[0] == "cat" and len(tokens) >= 2:
        return [_inspect(path) for path in tokens[1:]]
    if tokens[0] == "head" and len(tokens) >= 4 and tokens[1] == "-n":
        if not re.fullmatch(r"[1-9][0-9]{0,8}", tokens[2]):
            raise ProgressViolation("Head requires a bounded positive decimal line count")
        return [_inspect(path, 1, int(tokens[2])) for path in tokens[3:]]
    # Without -s, sed numbers lines across all its input files cumulatively.
    # A pure classifier cannot map that range to each file's coverage, so only
    # one file is approved for this form.
    if tokens[0] == "sed" and len(tokens) == 4 and tokens[1] == "-n":
        match = re.fullmatch(r"([1-9][0-9]{0,8})(?:,([1-9][0-9]{0,8}))?p", tokens[2])
        if not match:
            raise ProgressViolation("Sed supports only one explicit numeric print range")
        start = int(match[1])
        end = int(match[2] or match[1])
        return [_inspect(tokens[3], start, end)]
    if (len(tokens) in {4, 5} and tokens[:3] == list(FOCUSED_TEST_ARGV[:3])
            and (len(tokens) == 4 or tokens[3] == "--test-reporter=tap")
            and normalize_path(tokens[-1]) == FOCUSED_TEST_ARGV[3]):
        # Reporter selection changes evidence formatting, not the selected test
        # operation. Retain the actual reviewed argv for durable test receipts.
        argv = FOCUSED_TEST_ARGV if len(tokens) == 4 else FOCUSED_TEST_TAP_ARGV
        return [{"kind": "focused_test", "argv": list(argv)}]
    if tokens[0] == "node":
        return [_roadmap(tokens)]
    raise ProgressViolation("Terminal command is outside the reviewed progress grammar")


def _terminal(action):
    for field in ("is_input", "reset"):
        if field in action and action[field] is not False:
            raise ProgressViolation("Interactive input and terminal resets are not approved")
    timeout = action.get("timeout")
    if timeout is not None and (type(timeout) not in (int, float)
                                or not math.isfinite(timeout) or not 0 < timeout <= 90):
        raise ProgressViolation("Terminal timeout must be positive and at most 90 seconds")
    groups = _terminal_tokens(action.get("command"))
    if len(groups) == 1:
        return _simple_terminal(groups[0])
    if len(groups) != 3:
        raise ProgressViolation("Only the complete roadmap review/render/check chain is approved")
    operations = [_roadmap(group) for group in groups]
    if [op["phase"] for op in operations] != ["review", "render", "check"]:
        raise ProgressViolation("Roadmap chain must run review, render, then check")
    return operations


def classify_action(event):
    """Classify one ActionEvent into normalized operations or fail closed."""
    if not isinstance(event, dict) or event.get("kind") != "ActionEvent":
        raise ProgressViolation("A genuine action event is required")
    action = event.get("action")
    if not isinstance(action, dict):
        raise ProgressViolation("Action payload must be an object")
    tool = event.get("tool_name")
    if tool == "file_editor":
        return _file_editor(action)
    if tool == "terminal":
        return _terminal(action)
    if tool == "finish":
        message = action.get("message")
        if not isinstance(message, str) or not message.strip() or len(message) > 65536:
            raise ProgressViolation("Finish requires a bounded nonempty handoff")
        return [{"kind": "finish", "message": message}]
    raise ProgressViolation("Unknown tool is outside the reviewed progress grammar")


def unmatched_actions(events):
    """Return unresolved actions in recorded order, including unresolved finish.

    SDK observations and rejection observations resolve action IDs. A tool-bound
    AgentErrorEvent resolves the corresponding tool_call_id. General agent errors
    do not silently resolve an unrelated pending action. Repeated identical event
    delivery is harmless; conflicting reuse of an action ID fails closed.
    """
    if not isinstance(events, (list, tuple)):
        raise ProgressViolation("Events must be an ordered collection")
    actions, resolved, errored_calls = {}, set(), set()
    for event in events:
        if not isinstance(event, dict):
            raise ProgressViolation("Event must be an object")
        kind = event.get("kind")
        if kind == "ActionEvent":
            ident = event.get("id")
            if not isinstance(ident, str) or not ident:
                raise ProgressViolation("Action has no stable event ID")
            if event.get("action") is None:
                continue  # Installed SDK excludes unvalidated tool payloads.
            if ident in actions and actions[ident] != event:
                raise ProgressViolation("Conflicting action event ID")
            actions[ident] = event
        elif kind in {"ObservationEvent", "UserRejectObservation"}:
            ident = event.get("action_id")
            observation = event.get("observation")
            if ident is None and isinstance(observation, dict):
                ident = observation.get("action_id")
            if isinstance(ident, str) and ident:
                resolved.add(ident)
        elif kind == "AgentErrorEvent":
            call_id = event.get("tool_call_id")
            if isinstance(call_id, str) and call_id:
                errored_calls.add(call_id)
    return [event for ident, event in actions.items()
            if ident not in resolved and event.get("tool_call_id") not in errored_calls]
