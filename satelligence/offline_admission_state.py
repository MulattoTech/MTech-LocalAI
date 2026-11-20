"""Bounded projection of a caller-supplied private offline snapshot.

This module never starts a process, uses the network, imports application code,
or attests to the source container. Capture claims belong to the caller. Only
exact reviewed installed schemas may be projected; an offline report never
authorizes startup. SQLite coordination is confined to an owned disposable
working copy so the supplied evidence is preserved.
"""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import struct
import sys
import tempfile
import time


SCHEMA_VERSION = 1
CAPTURE_NAME = 'capture.json'
MEMBER_LIMITS = {
    'settings.json': 1024 * 1024,
    'automations.db': 32 * 1024 * 1024,
    'automations.db-wal': 16 * 1024 * 1024,
    'automations.db-shm': 1024 * 1024,
    'automations.db-journal': 16 * 1024 * 1024,
}
CAPTURE_LIMIT = 64 * 1024
JSON_DEPTH_LIMIT = 32
JSON_NODE_LIMIT = 20000
ROW_LIMIT = 10000
CHUNK_BYTES = 64 * 1024
DEFAULT_TIMEOUT_SECONDS = 5.0
MAX_TIMEOUT_SECONDS = 30.0
SHA256 = re.compile(r'[0-9a-f]{64}\Z')
CONTRACT_ID = re.compile(r'[A-Za-z0-9._-]{1,80}\Z')

# Pins the reviewed public-source receipt, not the running compiled server.
# The caller reports its match; the module does not attest to Docker or runtime.
SUPPORTED_CONTRACT_ID = 'canvas-1.40.0-state-v1'
SUPPORTED_CONTRACT_SHA256 = '884785b87149ea473bcaa30ef7032bc94a49273a27297eb08a8ceb65ee40a097'

# Conditional schema projection only: OpenHands automation commit
# 1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e, Alembic revision 037.
# Every column of each selected table is checked; other table semantics,
# defaults, indexes and the active compiled server remain unqualified.
TABLE_SIGNATURES = {
    'automations': {
        'id': ('CHAR(32)', 1, 1),
        'user_id': ('CHAR(32)', 1, 0),
        'run_as_kind': ('VARCHAR(16)', 1, 0),
        'created_by_user_id': ('CHAR(32)', 1, 0),
        'org_id': ('CHAR(32)', 1, 0),
        'name': ('VARCHAR(500)', 1, 0),
        'description': ('TEXT', 0, 0),
        'telemetry_distinct_id': ('VARCHAR(256)', 0, 0),
        'prompt': ('TEXT', 0, 0),
        'preset_metadata': ('JSON', 0, 0),
        'model': ('VARCHAR(64)', 0, 0),
        'agent_profile_id': ('CHAR(32)', 0, 0),
        'plugin_spec': ('JSON', 0, 0),
        'trigger': ('JSON', 1, 0),
        'observability_associations': ('JSON', 0, 0),
        'tags': ('JSON', 1, 0),
        'tarball_path': ('TEXT', 1, 0),
        'setup_script_path': ('TEXT', 0, 0),
        'entrypoint': ('TEXT', 1, 0),
        'timeout': ('INTEGER', 0, 0),
        'keep_alive': ('BOOLEAN', 0, 0),
        'enabled': ('BOOLEAN', 1, 0),
        'state': ('VARCHAR(20)', 1, 0),
        'disabled_reason': ('TEXT', 0, 0),
        'disabled_detail': ('JSON', 0, 0),
        'disabled_at': ('DATETIME', 0, 0),
        'deleted_at': ('DATETIME', 0, 0),
        'last_triggered_at': ('DATETIME', 0, 0),
        'last_polled_at': ('DATETIME', 0, 0),
        'created_at': ('DATETIME', 1, 0),
        'updated_at': ('DATETIME', 1, 0),
    },
    'automation_runs': {
        'id': ('CHAR(32)', 1, 1),
        'automation_id': ('CHAR(32)', 1, 0),
        'telemetry_distinct_id': ('VARCHAR(256)', 0, 0),
        'status': ('VARCHAR(20)', 1, 0),
        'error_detail': ('TEXT', 0, 0),
        'status_detail': ('JSON', 0, 0),
        'current_phase': ('VARCHAR(200)', 0, 0),
        'conversation_id': ('VARCHAR(255)', 0, 0),
        'cost': ('FLOAT', 0, 0),
        'timeout_at': ('DATETIME', 0, 0),
        'sandbox_id': ('VARCHAR(255)', 0, 0),
        'subject_key': ('VARCHAR(500)', 0, 0),
        'subject_released_at': ('DATETIME', 0, 0),
        'sandbox_cleanup_due_at': ('DATETIME', 0, 0),
        'bash_command_id': ('VARCHAR(64)', 0, 0),
        'trigger_source': ('VARCHAR(32)', 0, 0),
        'triggered_by_user_id': ('CHAR(32)', 0, 0),
        'trigger_event_id': ('CHAR(32)', 0, 0),
        'observability_parent_span_context': ('TEXT', 0, 0),
        'observability_associations': ('JSON', 0, 0),
        'event_payload': ('JSON', 0, 0),
        'run_metadata': ('JSON', 0, 0),
        'resolved_runtime': ('JSON', 0, 0),
        'created_at': ('DATETIME', 1, 0),
        'started_at': ('DATETIME', 0, 0),
        'completed_at': ('DATETIME', 0, 0),
    },
    'automation_git_sync_org_config': {
        'org_id': ('CHAR(32)', 1, 1),
        'overrides': ('TEXT', 1, 0),
        'configured_by_user_id': ('CHAR(32)', 0, 0),
        'last_synced_commit': ('VARCHAR(64)', 0, 0),
        'last_synced_path': ('VARCHAR(255)', 0, 0),
        'last_run_at': ('DATETIME', 0, 0),
        'last_error': ('TEXT', 0, 0),
        'last_error_at': ('DATETIME', 0, 0),
        'sync_started_at': ('DATETIME', 0, 0),
        'consecutive_auth_failures': ('INTEGER', 1, 0),
        'created_at': ('DATETIME', 1, 0),
        'updated_at': ('DATETIME', 1, 0),
    },
    'integration_events': {
        'id': ('CHAR(32)', 1, 1),
        'org_id': ('CHAR(32)', 1, 0),
        'source': ('VARCHAR(255)', 1, 0),
        'provider_event_id': ('VARCHAR(255)', 0, 0),
        'event_key': ('VARCHAR(255)', 1, 0),
        'payload': ('JSON', 1, 0),
        'matched_count': ('INTEGER', 1, 0),
        'received_at': ('DATETIME', 1, 0),
    },
    'alembic_version': {'version_num': ('VARCHAR(32)', 1, 1)},
}
AUTOMATION_STATES = frozenset(('ACTIVE', 'INACTIVE', 'DRAFT'))
RUN_STATES = frozenset(('PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED', 'SKIPPED'))
UUID_HEX = re.compile(r'[0-9a-f]{32}\Z')
MISSING = object()



class ProjectionError(Exception):
    """A fixed public code; never carry private input or an underlying error."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class Budget:
    def __init__(self, seconds: float):
        self.started = time.monotonic()
        self.deadline = self.started + seconds

    def check(self) -> None:
        if time.monotonic() >= self.deadline:
            raise ProjectionError('TIME_BUDGET_EXHAUSTED')

    def progress(self) -> int:
        return int(time.monotonic() >= self.deadline)


def _reject_constant(_value):
    raise ProjectionError('INVALID_JSON')


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ProjectionError('INVALID_JSON')
    return number


def _bounded_int(value):
    if len(value.lstrip('-')) > 20:
        raise ProjectionError('INVALID_JSON')
    return int(value)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProjectionError('INVALID_JSON')
        result[key] = value
    return result


def strict_json(data: bytes, budget: Budget):
    """Decode bounded UTF-8 JSON without duplicates or non-finite numbers."""
    budget.check()
    depth = 0
    quoted = escaped = False
    for offset, char in enumerate(data):
        if offset % CHUNK_BYTES == 0:
            budget.check()
        if quoted:
            if escaped:
                escaped = False
            elif char == 92:
                escaped = True
            elif char == 34:
                quoted = False
        elif char == 34:
            quoted = True
        elif char in (91, 123):
            depth += 1
            if depth > JSON_DEPTH_LIMIT:
                raise ProjectionError('JSON_LIMIT_EXCEEDED')
        elif char in (93, 125):
            depth -= 1
    try:
        value = json.loads(data.decode('utf-8', 'strict'),
                           object_pairs_hook=_unique_object,
                           parse_float=_finite_float, parse_int=_bounded_int,
                           parse_constant=_reject_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise ProjectionError('INVALID_JSON') from None
    stack = [value]
    nodes = 0
    while stack:
        budget.check()
        item = stack.pop()
        nodes += 1
        if nodes > JSON_NODE_LIMIT:
            raise ProjectionError('JSON_LIMIT_EXCEEDED')
        if isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return value


def _regular_file(info) -> bool:
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not (getattr(info, 'st_file_attributes', 0)
                     & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)))


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
            info.st_ctime_ns, info.st_mode, info.st_nlink)


def _same_open_identity(path_info, handle_info) -> bool:
    if sys.platform != 'win32':
        return _identity(path_info) == _identity(handle_info)
    # Python 3.12 on Windows can expose birth time through lstat.ctime and
    # change time through fstat.ctime. Compare shared fields across APIs;
    # retain the full ctime comparison within each API before/after the read.
    shared = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_mode', 'st_nlink')
    if any(getattr(path_info, field) != getattr(handle_info, field) for field in shared):
        return False
    path_birth = getattr(path_info, 'st_birthtime_ns', None)
    handle_birth = getattr(handle_info, 'st_birthtime_ns', None)
    return path_birth is None or handle_birth is None or path_birth == handle_birth


def _read_regular(path: Path, limit: int, budget: Budget) -> tuple[bytes, tuple]:
    budget.check()
    try:
        before = path.lstat()
        if not _regular_file(before):
            raise ProjectionError('UNSAFE_SNAPSHOT_MEMBER')
        if before.st_size > limit:
            raise ProjectionError('MEMBER_LIMIT_EXCEEDED')
        flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            if not _regular_file(opened) or not _same_open_identity(before, opened):
                raise ProjectionError('SNAPSHOT_CHANGED')
            pieces = []
            total = 0
            while True:
                budget.check()
                piece = stream.read(min(CHUNK_BYTES, limit + 1 - total))
                if not piece:
                    break
                pieces.append(piece)
                total += len(piece)
                if total > limit:
                    raise ProjectionError('MEMBER_LIMIT_EXCEEDED')
            if _identity(os.fstat(stream.fileno())) != _identity(opened):
                raise ProjectionError('SNAPSHOT_CHANGED')
        if _identity(path.lstat()) != _identity(before):
            raise ProjectionError('SNAPSHOT_CHANGED')
        budget.check()
        return b''.join(pieces), _identity(before)
    except OSError:
        raise ProjectionError('SNAPSHOT_READ_FAILED') from None


def _capture(data: bytes, budget: Budget) -> dict:
    value = strict_json(data, budget)
    fields = {'schema_version', 'capture_complete', 'container_stable',
              'source_contract', 'files', 'projection_scope'}
    if (type(value) is not dict or set(value) != fields
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or type(value['capture_complete']) is not bool
            or type(value['container_stable']) is not bool
            or type(value['source_contract']) is not dict
            or type(value['files']) is not dict
            or set(value['files']) != set(MEMBER_LIMITS)):
        raise ProjectionError('INVALID_CAPTURE')
    source = value['source_contract']
    if (set(source) != {'id', 'matched', 'fingerprint_sha256'}
            or type(source['id']) is not str or CONTRACT_ID.fullmatch(source['id']) is None
            or type(source['matched']) is not bool
            or source['fingerprint_sha256'] is not None
            and (type(source['fingerprint_sha256']) is not str
                 or SHA256.fullmatch(source['fingerprint_sha256']) is None)
            or source['matched'] and source['fingerprint_sha256'] is None):
        raise ProjectionError('INVALID_CAPTURE')
    scope = value['projection_scope']
    if (type(scope) is not list or any(type(item) is not str for item in scope)
            or len(scope) != len(set(scope))
            or not set(scope).issubset({'settings', 'automation'})):
        raise ProjectionError('INVALID_CAPTURE')
    for name, entry in value['files'].items():
        if type(entry) is not dict or type(entry.get('state')) is not str:
            raise ProjectionError('INVALID_CAPTURE')
        if entry['state'] == 'present':
            if (set(entry) != {'state', 'size', 'sha256'}
                    or type(entry['size']) is not int or entry['size'] < 0
                    or entry['size'] > MEMBER_LIMITS[name]
                    or type(entry['sha256']) is not str
                    or SHA256.fullmatch(entry['sha256']) is None):
                raise ProjectionError('INVALID_CAPTURE')
        elif entry['state'] not in ('absent', 'unknown') or set(entry) != {'state'}:
            raise ProjectionError('INVALID_CAPTURE')
    return value


def _read_snapshot(root: Path, budget: Budget):
    try:
        info = root.lstat()
        if (not stat.S_ISDIR(info.st_mode)
                or getattr(info, 'st_file_attributes', 0)
                & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)):
            raise ProjectionError('UNSAFE_SNAPSHOT_DIRECTORY')
        members = set()
        with os.scandir(root) as directory:
            for entry in directory:
                budget.check()
                members.add(entry.name)
                if len(members) > len(MEMBER_LIMITS) + 1:
                    raise ProjectionError('UNEXPECTED_SNAPSHOT_MEMBER')
        if not members.issubset({CAPTURE_NAME, *MEMBER_LIMITS}):
            raise ProjectionError('UNEXPECTED_SNAPSHOT_MEMBER')
        data, identity = _read_regular(root / CAPTURE_NAME, CAPTURE_LIMIT, budget)
        capture = _capture(data, budget)
        identities = {CAPTURE_NAME: identity}
        contents = {}
        for name, limit in MEMBER_LIMITS.items():
            budget.check()
            entry = capture['files'][name]
            if entry['state'] != 'present':
                if name in members:
                    raise ProjectionError('CAPTURE_MEMBER_MISMATCH')
                continue
            payload, identity = _read_regular(root / name, limit, budget)
            if (len(payload) != entry['size']
                    or hashlib.sha256(payload).hexdigest() != entry['sha256']):
                raise ProjectionError('CAPTURE_MEMBER_MISMATCH')
            contents[name] = payload
            identities[name] = identity
        return capture, contents, identities, members
    except OSError:
        raise ProjectionError('SNAPSHOT_READ_FAILED') from None


def _unchanged(root: Path, identities: dict, members: set, budget: Budget) -> None:
    try:
        budget.check()
        observed = set()
        with os.scandir(root) as directory:
            for entry in directory:
                budget.check()
                observed.add(entry.name)
                if len(observed) > len(MEMBER_LIMITS) + 1:
                    raise ProjectionError('SNAPSHOT_CHANGED')
        if observed != members:
            raise ProjectionError('SNAPSHOT_CHANGED')
        for name, identity in identities.items():
            budget.check()
            if _identity((root / name).lstat()) != identity:
                raise ProjectionError('SNAPSHOT_CHANGED')
    except OSError:
        raise ProjectionError('SNAPSHOT_CHANGED') from None


def _component(status: str, code: str, *, counts=None, observations=None) -> dict:
    return {'status': status, 'codes': [code], 'counts': counts or {},
            'observations': observations or {}}


def _report() -> dict:
    return {
        'schema_version': SCHEMA_VERSION,
        'mode': 'offline_projection',
        'admission': 'BLOCKED',
        'capture_evidence': 'caller_supplied_not_runtime_attested',
        'file_integrity_verified': False,
        'source_contract_supported': False,
        'errors': [],
        'components': {
            'settings': _component('unknown', 'NOT_INSPECTED'),
            'automation': _component('unknown', 'NOT_INSPECTED'),
            'conversations': _component('unknown', 'CONVERSATION_ADAPTER_UNQUALIFIED'),
            'retention': _component('unknown', 'RETENTION_ADAPTER_UNQUALIFIED'),
            'accounting': _component('unknown', 'INFERENCE_ACCOUNTING_UNQUALIFIED'),
            'active_binary_semantics': _component('unknown', 'ACTIVE_BINARY_NOT_ATTESTED'),
            'effective_policy': _component('unknown', 'EFFECTIVE_CONVERSATION_NOT_OBSERVED'),
            'runtime_features': _component('unknown', 'RUNTIME_HOOKS_TOOLS_FALLBACKS_UNQUALIFIED'),
            'cleanup': _component('unknown', 'SCOPED_CLEANUP_NOT_QUALIFIED'),
        },
    }


def _supported(contract: dict) -> bool:
    return (SUPPORTED_CONTRACT_ID is not None and SUPPORTED_CONTRACT_SHA256 is not None
            and contract['matched'] is True and contract['id'] == SUPPORTED_CONTRACT_ID
            and contract['fingerprint_sha256'] == SUPPORTED_CONTRACT_SHA256)


def _at(value, *path):
    for key in path:
        if type(value) is not dict or key not in value:
            return MISSING
        value = value[key]
    return value


def _matches(value, expected):
    if value is MISSING or type(value) is not type(expected):
        return None
    return value == expected


def _empty(value, kind, *, nullable=False):
    if nullable and value is None:
        return True
    if type(value) is not kind:
        return None
    return not value


def _null(value):
    if value is MISSING:
        return None
    return value is None


def _terminal_spec(value):
    if type(value) is not list:
        return None
    if len(value) != 1:
        return False
    tool = value[0]
    if (type(tool) is not dict or set(tool) != {'name', 'params'}
            or type(tool['name']) is not str or type(tool['params']) is not dict):
        return None
    return tool['name'] == 'terminal' and not tool['params']


def _condenser_no_llm(value):
    if (type(value) is not dict or type(value.get('enabled')) is not bool
            or value.get('condenser_kind') not in ('llm_summarizing', 'no_op')):
        return None
    return not value['enabled'] or value['condenser_kind'] == 'no_op'


def _always_confirm(value):
    mode = _at(value, 'confirmation_mode')
    if type(mode) is not bool:
        return None
    if not mode:
        return False
    analyzer = _at(value, 'security_analyzer')
    if analyzer is None or analyzer == 'none':
        return True
    if analyzer == 'llm':
        return False
    return None


def _settings_projection(data: bytes, budget: Budget) -> dict:
    """Selected saved fields under the reference schema, not effective policy."""
    value = strict_json(data, budget)
    if any(_matches(_at(value, *path), expected) is not True for path, expected in (
        (('schema_version',), 7),
        (('agent_settings', 'schema_version'), 10),
        (('conversation_settings', 'schema_version'), 1),
    )):
        return _component('unknown', 'SETTINGS_SCHEMA_UNSUPPORTED')
    agent = value['agent_settings']
    conversation = value['conversation_settings']
    llm = _at(agent, 'llm')
    context = _at(agent, 'agent_context')
    verification = _at(agent, 'verification')
    checks = {
        'openhands_agent': _matches(_at(agent, 'agent_kind'), 'openhands'),
        'expected_agent_class': _matches(_at(agent, 'agent'), 'CodeActAgent'),
        'local_model_matches': _matches(_at(llm, 'model'), 'openai/mtech-local'),
        'local_base_url_matches': _matches(_at(llm, 'base_url'), 'http://host.docker.internal:1234/v1'),
        'chat_api_explicit': _matches(_at(llm, 'api_mode'), 'chat'),
        'direct_api_auth': _matches(_at(llm, 'auth_type'), 'api_key'),
        'provider_connection_absent': _null(_at(llm, 'provider_connection_id')),
        'subscription_vendor_absent': _null(_at(llm, 'subscription_vendor')),
        'subscription_disabled': _matches(_at(llm, 'is_subscription'), False),
        'input_limit_matches': _matches(_at(llm, 'max_input_tokens'), 24576),
        'output_limit_matches': _matches(_at(llm, 'max_output_tokens'), 4096),
        'message_limit_matches': _matches(_at(llm, 'max_message_chars'), 8000),
        'normal_retries_disabled': _matches(_at(llm, 'num_retries'), 0),
        'request_timeout_matches': _matches(_at(llm, 'timeout'), 180),
        'streaming_disabled': _matches(_at(llm, 'stream'), False),
        'prompt_cache_disabled': _matches(_at(llm, 'caching_prompt'), False),
        'native_tool_calls_enabled': _matches(_at(llm, 'native_tool_calling'), True),
        'extra_headers_empty': _empty(_at(llm, 'extra_headers'), dict, nullable=True),
        'extra_body_empty': _empty(_at(llm, 'litellm_extra_body'), dict),
        'terminal_spec_only': _terminal_spec(_at(agent, 'tools')),
        'one_tool_at_a_time': _matches(_at(agent, 'tool_concurrency_limit'), 1),
        'classifier_disabled': _matches(_at(agent, 'enable_classify_and_switch_llm_tool'), False),
        'agent_meta_profile_absent': _null(_at(agent, 'active_meta_profile')),
        'inline_meta_profile_absent': _null(_at(agent, 'meta_profile')),
        'meta_profile_llms_empty': _empty(_at(agent, 'meta_profile_llms'), dict),
        'mcp_servers_empty': _empty(_at(agent, 'mcp_config'), dict),
        'persona_override_absent': _null(_at(agent, 'persona')),
        'condenser_has_no_llm_under_reference_mapping': _condenser_no_llm(_at(agent, 'condenser')),
        'critic_disabled': _matches(_at(verification, 'critic_enabled'), False),
        'iterative_refinement_disabled': _matches(_at(verification, 'enable_iterative_refinement'), False),
        'explicit_skills_empty': _empty(_at(context, 'skills'), list),
        'marketplaces_empty': _empty(_at(context, 'registered_marketplaces'), list),
        'context_secrets_empty': _empty(_at(context, 'secrets'), dict, nullable=True),
        'system_suffix_absent': _null(_at(context, 'system_message_suffix')),
        'user_suffix_absent': _null(_at(context, 'user_message_suffix')),
        'iterations_setting_matches': _matches(_at(conversation, 'max_iterations'), 8),
        'always_confirm_under_reference_mapping': _always_confirm(conversation),
        'local_workspace_runtime': _matches(_at(conversation, 'default_runtime'), 'local'),
        'active_profile_indirection_absent': _null(_at(value, 'active_profile')),
        'agent_profile_indirection_absent': _null(_at(value, 'active_agent_profile_id')),
        'envelope_meta_profile_absent': _null(_at(value, 'active_meta_profile')),
    }
    for field in ('load_user_skills', 'load_public_skills', 'load_project_skills', 'load_memory'):
        checks[field + '_disabled'] = _matches(_at(context, field), False)
    budget.check()
    # These runtime fields are excluded from ordinary persisted serialization.
    # An explicit non-null fallback is evidence of a mismatch; its absence is
    # deliberately not reported as proof that runtime fallback is disabled.
    fallback = _at(llm, 'fallback_strategy')
    if fallback is not MISSING and fallback is not None:
        checks['explicit_fallback_absent'] = False
    counts = {
        'matched_fields': sum(item is True for item in checks.values()),
        'mismatched_fields': sum(item is False for item in checks.values()),
        'unverified_fields': sum(item is None for item in checks.values()),
    }
    if counts['mismatched_fields']:
        status, code = 'blocked', 'SAVED_PROFILE_DIFFERS_FROM_PILOT'
    elif counts['unverified_fields']:
        status, code = 'unknown', 'SAVED_PROFILE_FIELDS_UNVERIFIED'
    else:
        status, code = 'verified', 'SELECTED_SAVED_FIELDS_MATCH'
    result = _component(status, code, counts=counts, observations=checks)
    result['scope'] = 'selected_saved_fields_conditional_on_reference_schema'
    return result


def _database_authorizer(action, first, second, database, source):
    if source is not None:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and database == 'main':
        return sqlite3.SQLITE_OK
    # SQLite reports COUNT(*)'s table read without a database or column name.
    # ATTACH is denied and this connection has no caller-created temp objects.
    if (action == sqlite3.SQLITE_READ and database is None and second == ''
            and type(first) is str):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and second in ('count', 'min', 'max', 'length', 'typeof'):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and first == 'table_xinfo':
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _wal_checksum(data, order: str, seed: tuple[int, int], budget: Budget):
    first, second = seed
    for index, (left, right) in enumerate(struct.iter_unpack(order + 'II', data)):
        if index % 8192 == 0:
            budget.check()
        first = (first + left + second) & 0xffffffff
        second = (second + right + first) & 0xffffffff
    return first, second


def _validate_wal(contents: dict, budget: Budget) -> None:
    """Reject WAL evidence SQLite could silently ignore as an invalid tail.

    Reference: sqlite.org/fileformat2.html, sections 4.1 and 4.2. This accepts
    complete checksum-valid frames only. Valid reset/stale or partial tails
    deliberately remain unsupported; no recovery or truncation is attempted.
    """
    main = contents['automations.db']
    if len(main) < 100 or not main.startswith(b'SQLite format 3\x00'):
        raise ProjectionError('AUTOMATION_DATABASE_INVALID')
    page_size = int.from_bytes(main[16:18], 'big')
    if page_size == 1:
        page_size = 65536
    if (page_size < 512 or page_size > 65536 or page_size & (page_size - 1)
            or len(main) < page_size or len(main) % page_size
            or main[18:20] not in (b'\x01\x01', b'\x02\x02')):
        raise ProjectionError('AUTOMATION_DATABASE_INVALID')
    wal = contents.get('automations.db-wal', b'')
    if not wal:
        return
    if len(wal) < 32 or main[18:20] != b'\x02\x02':
        raise ProjectionError('WAL_INVALID_OR_UNSUPPORTED')
    magic, version, wal_page_size, _sequence, salt1, salt2, check1, check2 = struct.unpack_from('>8I', wal)
    if (magic not in (0x377f0682, 0x377f0683) or version != 3007000
            or wal_page_size != page_size or (len(wal) - 32) % (24 + page_size)):
        raise ProjectionError('WAL_INVALID_OR_UNSUPPORTED')
    order = '<' if magic == 0x377f0682 else '>'
    view = memoryview(wal)
    checksum = _wal_checksum(view[:24], order, (0, 0), budget)
    if checksum != (check1, check2):
        raise ProjectionError('WAL_INVALID_OR_UNSUPPORTED')
    for offset in range(32, len(wal), 24 + page_size):
        budget.check()
        page, committed_size, first_salt, second_salt, check1, check2 = struct.unpack_from('>6I', wal, offset)
        if (not 1 <= page <= 0xfffffffe or committed_size > 0xfffffffe
                or (first_salt, second_salt) != (salt1, salt2)):
            raise ProjectionError('WAL_INVALID_OR_UNSUPPORTED')
        checksum = _wal_checksum(view[offset:offset + 8], order, checksum, budget)
        checksum = _wal_checksum(view[offset + 24:offset + 24 + page_size], order, checksum, budget)
        if checksum != (check1, check2):
            raise ProjectionError('WAL_INVALID_OR_UNSUPPORTED')
    budget.check()


@contextlib.contextmanager
def _database(contents: dict, budget: Budget):
    """Use WAL-aware readonly SQLite only against an owned disposable copy."""
    budget.check()
    _validate_wal(contents, budget)
    try:
        with tempfile.TemporaryDirectory(prefix='satelligence-offline-') as folder:
            root = Path(folder)
            for name in MEMBER_LIMITS:
                if not name.startswith('automations.db') or name not in contents:
                    continue
                budget.check()
                with (root / name).open('xb') as stream:
                    view = memoryview(contents[name])
                    for offset in range(0, len(view), CHUNK_BYTES):
                        budget.check()
                        stream.write(view[offset:offset + CHUNK_BYTES])
            # SHM is an architecture-specific transient index, not durable
            # evidence. Rebuild only this owned copy from the validated WAL.
            # The supplied snapshot's SHM bytes and listing remain untouched.
            (root / 'automations.db-shm').unlink(missing_ok=True)
            budget.check()
            uri = (root / 'automations.db').resolve().as_uri() + '?mode=ro'
            with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=0.05,
                                                    isolation_level=None)) as connection:
                connection.enable_load_extension(False)
                connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MEMBER_LIMITS['settings.json'])
                connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 16384)
                connection.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 128)
                connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
                connection.execute('PRAGMA query_only=ON')
                connection.execute('PRAGMA trusted_schema=OFF')
                if (connection.execute('PRAGMA query_only').fetchone() != (1,)
                        or connection.execute('PRAGMA trusted_schema').fetchone() != (0,)):
                    raise ProjectionError('SQLITE_GUARD_UNAVAILABLE')
                connection.set_progress_handler(budget.progress, 1000)
                connection.set_authorizer(_database_authorizer)
                yield connection
                budget.check()
    except sqlite3.Error:
        budget.check()
        raise ProjectionError('AUTOMATION_DATABASE_INVALID') from None
    except OSError:
        raise ProjectionError('PRIVATE_WORKCOPY_UNAVAILABLE') from None


def _rows(connection, statement: str, budget: Budget, *, parameters=(), limit=ROW_LIMIT):
    """Statements and identifiers are module constants, never snapshot text."""
    budget.check()
    result = []
    with contextlib.closing(connection.execute(statement, parameters)) as cursor:
        while True:
            budget.check()
            row = cursor.fetchone()
            if row is None:
                return result
            result.append(row)
            if len(result) > limit:
                raise ProjectionError('DATABASE_ROW_LIMIT_EXCEEDED')


def _selected_schema(connection, budget: Budget) -> None:
    objects = _rows(connection, 'SELECT name, type, sql FROM sqlite_schema', budget, limit=512)
    tables = set()
    for name, kind, definition in objects:
        budget.check()
        if type(name) is not str or kind not in ('table', 'index'):
            raise ProjectionError('AUTOMATION_SCHEMA_UNSUPPORTED')
        if kind == 'table':
            if (type(definition) is not str
                    or re.match(r'\s*CREATE\s+TABLE\b', definition, re.IGNORECASE) is None):
                raise ProjectionError('AUTOMATION_SCHEMA_UNSUPPORTED')
            tables.add(name)
    if not set(TABLE_SIGNATURES).issubset(tables):
        raise ProjectionError('AUTOMATION_SCHEMA_UNSUPPORTED')
    for name, expected in TABLE_SIGNATURES.items():
        # The identifier comes only from the module's fixed reviewed mapping.
        rows = _rows(connection, f'PRAGMA table_xinfo("{name}")', budget, limit=128)
        actual = {}
        for row in rows:
            if (len(row) != 7 or type(row[1]) is not str or type(row[2]) is not str
                    or type(row[3]) is not int or type(row[5]) is not int
                    or row[6] != 0 or row[1] in actual):
                raise ProjectionError('AUTOMATION_SCHEMA_UNSUPPORTED')
            actual[row[1]] = (row[2].upper(), row[3], row[5])
        if actual != expected:
            raise ProjectionError('AUTOMATION_SCHEMA_UNSUPPORTED')
    revisions = _rows(connection, 'SELECT version_num FROM alembic_version', budget, limit=2)
    if revisions != [('037',)]:
        raise ProjectionError('AUTOMATION_SCHEMA_UNSUPPORTED')


def _uuid(value) -> bool:
    return type(value) is str and UUID_HEX.fullmatch(value) is not None


def _timestamp(value, *, nullable=True) -> bool:
    if value is None:
        return nullable
    if (type(value) is not str or len(value) > 40
            or re.fullmatch(r'\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}'
                            r'(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?', value) is None):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def _automation_counts(connection, budget: Budget) -> dict:
    definitions = _rows(connection,
                        'SELECT id, enabled, state, deleted_at FROM automations', budget)
    counts = {
        'definition_rows': len(definitions), 'active_definition_rows': 0,
        'deleted_definition_rows': 0, 'inconsistent_definition_rows': 0,
        'run_rows': 0, 'pending_run_rows': 0, 'running_run_rows': 0,
        'manual_pending_run_rows': 0, 'manual_pending_under_inactive_rows': 0,
        'scheduled_cleanup_rows': 0, 'git_sync_rows': 0,
        'git_sync_override_rows': 0, 'git_sync_lease_rows': 0,
        'integration_event_rows': 0,
    }
    by_id = {}
    for identifier, enabled, state, deleted in definitions:
        budget.check()
        if (not _uuid(identifier) or identifier in by_id or type(enabled) is not int
                or enabled not in (0, 1) or type(state) is not str
                or state not in AUTOMATION_STATES or not _timestamp(deleted)):
            raise ProjectionError('AUTOMATION_RECORD_INVALID')
        by_id[identifier] = (enabled, state, deleted)
        counts['deleted_definition_rows'] += int(deleted is not None)
        counts['active_definition_rows'] += int(deleted is None and (enabled == 1 or state == 'ACTIVE'))
        counts['inconsistent_definition_rows'] += int((enabled == 1) != (state == 'ACTIVE'))
    runs = _rows(connection,
                 'SELECT id, automation_id, status, trigger_source, sandbox_cleanup_due_at, completed_at '
                 'FROM automation_runs', budget)
    counts['run_rows'] = len(runs)
    identifiers = set()
    for identifier, automation_id, status, trigger, cleanup, completed in runs:
        budget.check()
        if (not _uuid(identifier) or identifier in identifiers or not _uuid(automation_id)
                or automation_id not in by_id or type(status) is not str or status not in RUN_STATES
                or trigger is not None and (type(trigger) is not str or len(trigger) > 32)
                or not _timestamp(cleanup) or not _timestamp(completed)):
            raise ProjectionError('AUTOMATION_RECORD_INVALID')
        identifiers.add(identifier)
        counts['pending_run_rows'] += int(status == 'PENDING')
        counts['running_run_rows'] += int(status == 'RUNNING')
        counts['manual_pending_run_rows'] += int(status == 'PENDING' and trigger == 'manual')
        enabled, state, _deleted = by_id[automation_id]
        counts['manual_pending_under_inactive_rows'] += int(
            status == 'PENDING' and trigger == 'manual' and (enabled == 0 or state != 'ACTIVE'))
        counts['scheduled_cleanup_rows'] += int(cleanup is not None)
    # Do not select the secret-bearing override text. Presence/size/type and
    # lease metadata are enough to retain the effective-config blocker.
    sync = _rows(connection,
                 'SELECT org_id, typeof(overrides), length(overrides), sync_started_at '
                 'FROM automation_git_sync_org_config', budget)
    counts['git_sync_rows'] = len(sync)
    identifiers = set()
    for identifier, value_type, length, started in sync:
        budget.check()
        if (not _uuid(identifier) or identifier in identifiers or value_type != 'text'
                or type(length) is not int or length < 0 or length > CAPTURE_LIMIT
                or not _timestamp(started)):
            raise ProjectionError('AUTOMATION_RECORD_INVALID')
        identifiers.add(identifier)
        counts['git_sync_override_rows'] += int(length > 0)
        counts['git_sync_lease_rows'] += int(started is not None)
    # Never select integration payloads, names or arbitrary stored JSON.
    events = _rows(connection, 'SELECT received_at FROM integration_events', budget)
    for (received,) in events:
        budget.check()
        if not _timestamp(received, nullable=False):
            raise ProjectionError('AUTOMATION_RECORD_INVALID')
    counts['integration_event_rows'] = len(events)
    return counts


def _automation_projection(contents: dict, capture: dict, budget: Budget) -> dict:
    if any(capture['files'][name]['state'] == 'unknown'
           for name in MEMBER_LIMITS if name.startswith('automations.db')):
        return _component('unknown', 'AUTOMATION_CAPTURE_INCOMPLETE')
    if 'automations.db' not in contents:
        return _component('unknown', 'AUTOMATION_DATABASE_MISSING')
    if contents.get('automations.db-journal'):
        return _component('unknown', 'ROLLBACK_JOURNAL_UNSUPPORTED')
    budget.check()
    with _database(contents, budget) as connection:
        _selected_schema(connection, budget)
        counts = _automation_counts(connection, budget)
    actionable = any(counts[name] for name in (
        'active_definition_rows', 'inconsistent_definition_rows', 'pending_run_rows',
        'running_run_rows', 'scheduled_cleanup_rows', 'git_sync_lease_rows'))
    if actionable:
        status, code = 'blocked', 'AUTOMATION_ACTIONABLE_STATE_PRESENT'
    elif counts['git_sync_rows'] or counts['integration_event_rows'] or counts['run_rows']:
        status, code = 'unknown', 'AUTOMATION_EFFECTIVE_CONFIG_OR_RETENTION_UNQUALIFIED'
    else:
        status, code = 'verified', 'SELECTED_AUTOMATION_COUNTS_INACTIVE'
    result = _component(status, code, counts=counts, observations={
        'event_retention_applicable': bool(counts['integration_event_rows']),
        'workspace_retention_verified': False,
        'effective_integrations_verified': False,
        'override_contents_inspected': False,
    })
    result['scope'] = 'selected_table_counts_conditional_on_reference_schema'
    return result


def _timeout(value) -> float:
    if type(value) not in (int, float):
        raise ValueError('Invalid time budget.')
    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError('Invalid time budget.') from None
    if not math.isfinite(number) or number <= 0 or number > MAX_TIMEOUT_SECONDS:
        raise ValueError('Invalid time budget.')
    return number


def _unavailable(report: dict, code: str) -> None:
    report['errors'] = [code]
    for name in ('settings', 'automation'):
        current = report['components'][name]
        if current['status'] == 'blocked':
            # Later uncertainty cannot erase a positive-risk observation.
            if code not in current['codes']:
                current['codes'].append(code)
        else:
            report['components'][name] = _component('unknown', 'PROJECTION_UNAVAILABLE')


def inspect_snapshot(snapshot_dir, *, timeout_seconds=DEFAULT_TIMEOUT_SECONDS) -> dict:
    """Return safe partial evidence, never startup authorization.

    The time budget is cooperative between bounded file operations and SQLite
    VM callbacks. It is not a hard deadline for a stalled filesystem syscall.
    """
    seconds = _timeout(timeout_seconds)
    budget = Budget(seconds)
    report = _report()
    try:
        root = Path(snapshot_dir)
        capture, contents, identities, members = _read_snapshot(root, budget)
        report['file_integrity_verified'] = True
        if not capture['capture_complete'] or not capture['container_stable']:
            raise ProjectionError('CAPTURE_COHERENCE_UNCONFIRMED')
        if not _supported(capture['source_contract']):
            raise ProjectionError('SOURCE_CONTRACT_UNSUPPORTED')
        report['source_contract_supported'] = True
        if 'settings' in capture['projection_scope']:
            if 'settings.json' in contents:
                try:
                    report['components']['settings'] = _settings_projection(contents['settings.json'], budget)
                except ProjectionError as error:
                    report['components']['settings'] = _component('unknown', error.code)
            else:
                report['components']['settings'] = _component('unknown', 'SETTINGS_MISSING')
        if 'automation' in capture['projection_scope']:
            try:
                report['components']['automation'] = _automation_projection(contents, capture, budget)
            except ProjectionError as error:
                report['components']['automation'] = _component('unknown', error.code)
        _unchanged(root, identities, members, budget)
    except ProjectionError as error:
        _unavailable(report, error.code)
        if error.code == 'SNAPSHOT_CHANGED':
            report['file_integrity_verified'] = False
    except (OSError, ValueError, TypeError, RecursionError, sqlite3.Error):
        _unavailable(report, 'PROJECTION_FAILED')
    return report


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        self.exit(2, 'Invalid options. Use --help for the supported offline interface.\n')


def main(argv=None) -> int:
    parser = SafeArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', required=True, help='Caller-supplied private snapshot directory.')
    parser.add_argument('--timeout-seconds', type=float, default=DEFAULT_TIMEOUT_SECONDS,
                        help='Cooperative parsing budget, greater than zero and at most 30 seconds (default 5).')
    parser.add_argument('--json', action='store_true', help='Emit the safe aggregate report as JSON.')
    args = parser.parse_args(argv)
    try:
        _timeout(args.timeout_seconds)
    except ValueError:
        parser.error('invalid budget')
    report = inspect_snapshot(args.snapshot, timeout_seconds=args.timeout_seconds)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print('Offline projection: startup admission remains BLOCKED.')
        for name, result in report['components'].items():
            print(f"{name}: {result['status']} ({', '.join(result['codes'])})")
        if report['errors']:
            print('Report codes: ' + ', '.join(report['errors']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
