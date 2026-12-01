"""Review six fixed pilot policy groups against an existing offline snapshot.

This is a non-executable review artifact for a future new conversation. It does
not write a settings replacement, apply a policy, resolve saved profile pointers,
or authorize startup. Private settings exist only in bounded local memory; the
public result contains fixed targets and Boolean comparisons, never old values.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time
from types import ModuleType


DEFAULT_TIMEOUT_SECONDS = 5.0
MAX_TIMEOUT_SECONDS = 30.0
INSPECTOR_SOURCE_LIMIT = 64 * 1024
INSPECTOR_SHA256 = 'c971694e5b3f2e64bc7f573263a05084d3db53f493413b880deec1bab20419c5'

# Reference-schema paths, not an API request, JSON Patch, or settings document.
# Each value is public and fixed. No caller-supplied target is accepted.
TARGETS = (
    ('normal_retries_disabled', (
        (('agent_settings', 'llm', 'num_retries'), 'integer', 0),
    )),
    ('request_timeout_matches', (
        (('agent_settings', 'llm', 'timeout'), 'integer', 180),
    )),
    ('prompt_cache_disabled', (
        (('agent_settings', 'llm', 'caching_prompt'), 'boolean', False),
    )),
    ('terminal_spec_only', (
        (('agent_settings', 'tools'), 'array', [{'name': 'terminal', 'params': {}}]),
    )),
    ('condenser_has_no_llm_under_reference_mapping', (
        (('agent_settings', 'condenser', 'enabled'), 'boolean', False),
    )),
    ('always_confirm_under_reference_mapping', (
        (('conversation_settings', 'confirmation_mode'), 'boolean', True),
        (('conversation_settings', 'security_analyzer'), 'string', 'none'),
    )),
)

DEPENDENCY_CODES = {
    'active_profile': 'LLM_PROFILE_SELECTION_UNQUALIFIED',
    'active_agent_profile_id': 'AGENT_PROFILE_SELECTION_UNQUALIFIED',
    'effective_policy': 'EFFECTIVE_CONVERSATION_NOT_OBSERVED',
    'active_binary_semantics': 'ACTIVE_BINARY_NOT_ATTESTED',
    'runtime_features': 'RUNTIME_HOOKS_TOOLS_FALLBACKS_UNQUALIFIED',
    'automation': 'EFFECTIVE_BACKGROUND_CONFIGURATION_UNQUALIFIED',
    'conversations': 'CONVERSATION_ADAPTER_UNQUALIFIED',
    'retention': 'RETENTION_ADAPTER_UNQUALIFIED',
    'accounting': 'INFERENCE_ACCOUNTING_UNQUALIFIED',
    'cleanup': 'SCOPED_CLEANUP_NOT_QUALIFIED',
    'application': 'NEW_CONVERSATION_APPLICATION_NOT_QUALIFIED',
}


class ProposalError(Exception):
    """Only fixed public codes belong in this exception."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _regular(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not (getattr(info, 'st_file_attributes', 0)
                     & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400)))


def _load_state():
    """Execute only exact reviewed inspector bytes, without a .pyc or re-open."""
    path = Path(__file__).with_name('offline_admission_state.py')
    try:
        before = path.lstat()
        if not _regular(before) or before.st_size > INSPECTOR_SOURCE_LIMIT:
            raise ProposalError('INSPECTOR_SOURCE_UNQUALIFIED')
        flags = (os.O_RDONLY | getattr(os, 'O_BINARY', 0)
                 | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            if not _regular(opened) or opened.st_size > INSPECTOR_SOURCE_LIMIT:
                raise ProposalError('INSPECTOR_SOURCE_UNQUALIFIED')
            source = stream.read(INSPECTOR_SOURCE_LIMIT + 1)
        if (len(source) > INSPECTOR_SOURCE_LIMIT
                or hashlib.sha256(source).hexdigest() != INSPECTOR_SHA256):
            raise ProposalError('INSPECTOR_SOURCE_UNQUALIFIED')
        module = ModuleType('_satelligence_reviewed_offline_state')
        module.__file__ = str(path)
        exec(compile(source, str(path), 'exec'), module.__dict__)
        return module
    except ProposalError:
        raise
    except Exception:
        raise ProposalError('INSPECTOR_SOURCE_UNAVAILABLE') from None


def _unknown(code='NOT_INSPECTED'):
    return {'status': 'unknown', 'codes': [code], 'counts': {}, 'observations': {}}


def _report():
    dependencies = {name: {'status': 'unresolved', 'code': code}
                    for name, code in DEPENDENCY_CODES.items()}
    for name in ('active_profile', 'active_agent_profile_id'):
        dependencies[name]['saved_reference_absent'] = None
    return {
        'schema_version': 1,
        'mode': 'offline_policy_review',
        'proposal_id': 'sat-b01c-new-conversation-v1',
        'admission': 'BLOCKED',
        'executable': False,
        'application_scope': 'new_conversation_only',
        'capture_evidence': 'caller_supplied_not_runtime_attested',
        'status': 'unknown',
        'file_integrity_verified': False,
        'source_contract_supported': False,
        'simulation_completed': False,
        'errors': [],
        'targets': [
            {'comparison': group, 'assignments': [
                {'path': '/' + '/'.join(path), 'type': kind, 'value': copy.deepcopy(value)}
                for path, kind, value in assignments
            ]}
            for group, assignments in TARGETS
        ],
        'target_counts': {'comparison_groups': 6, 'field_assignments': 7},
        'comparison_scope': 'in_memory_selected_saved_fields_under_reference_schema',
        'before': _unknown(),
        'simulated_after': _unknown(),
        'preservation': {
            'profile_references_preserved': None,
            'untargeted_fields_preserved': None,
            'snapshot_unchanged': False,
        },
        'dependencies': dependencies,
    }


def _parent(value, path):
    for key in path[:-1]:
        if type(value) is not dict or key not in value:
            raise ProposalError('PROPOSAL_TARGET_SHAPE_UNSUPPORTED')
        value = value[key]
    if type(value) is not dict or path[-1] not in value:
        raise ProposalError('PROPOSAL_TARGET_SHAPE_UNSUPPORTED')
    return value


def _simulate(value, budget):
    """Produce an internal analytical copy, never a deliverable settings file."""
    budget.check()
    candidate = copy.deepcopy(value)
    for _group, assignments in TARGETS:
        for path, _kind, target in assignments:
            budget.check()
            parent = _parent(candidate, path)
            current = parent[path[-1]]
            if path == ('conversation_settings', 'security_analyzer'):
                if current is not None and (type(current) is not str
                                            or current not in ('none', 'llm')):
                    raise ProposalError('PROPOSAL_TARGET_SHAPE_UNSUPPORTED')
            elif type(current) is not type(target):
                raise ProposalError('PROPOSAL_TARGET_SHAPE_UNSUPPORTED')
            parent[path[-1]] = copy.deepcopy(target)
    # Restoring only the seven fixed fields must reconstruct the whole input.
    # This also checks both profile pointers and every private sibling field.
    restored = copy.deepcopy(candidate)
    for _group, assignments in TARGETS:
        for path, _kind, _target in assignments:
            _parent(restored, path)[path[-1]] = copy.deepcopy(_parent(value, path)[path[-1]])
    budget.check()
    if restored != value:
        raise ProposalError('SIMULATION_PRESERVATION_FAILED')
    return candidate


def _timeout(value):
    if type(value) not in (int, float):
        raise ValueError('Invalid time budget.')
    try:
        number = float(value)
    except (OverflowError, ValueError):
        raise ValueError('Invalid time budget.') from None
    if not math.isfinite(number) or not 0 < number <= MAX_TIMEOUT_SECONDS:
        raise ValueError('Invalid time budget.')
    return number


def _fail(report, code):
    report['status'] = 'unknown'
    report['simulation_completed'] = False
    report['simulated_after'] = _unknown('SIMULATION_UNAVAILABLE')
    report['preservation']['profile_references_preserved'] = None
    report['preservation']['untargeted_fields_preserved'] = None
    if code not in report['errors']:
        report['errors'].append(code)


def propose_snapshot(snapshot_dir, *, timeout_seconds=DEFAULT_TIMEOUT_SECONDS):
    """Return a safe policy-review artifact, never a replacement or permission.

    All existing manifest/member integrity checks apply. Only settings are
    projected; database bytes are integrity-checked but no SQLite connection is
    opened. The shared time budget is cooperative, not a hard syscall deadline.
    """
    seconds = _timeout(timeout_seconds)
    deadline = time.monotonic() + seconds
    report = _report()
    try:
        state = _load_state()
    except ProposalError as error:
        _fail(report, error.code)
        return report
    budget = state.Budget(seconds)
    budget.deadline = deadline
    identities = None
    try:
        root = Path(snapshot_dir)
        capture, contents, identities, members = state._read_snapshot(root, budget)
        if not capture['capture_complete'] or not capture['container_stable']:
            raise ProposalError('CAPTURE_COHERENCE_UNCONFIRMED')
        if not state._supported(capture['source_contract']):
            raise ProposalError('SOURCE_CONTRACT_UNSUPPORTED')
        report['source_contract_supported'] = True
        if 'settings' not in capture['projection_scope']:
            raise ProposalError('SETTINGS_OUT_OF_SCOPE')
        if 'settings.json' not in contents:
            raise ProposalError('SETTINGS_MISSING')
        before = state._settings_projection(contents['settings.json'], budget)
        report['before'] = before
        for name, comparison in (
            ('active_profile', 'active_profile_indirection_absent'),
            ('active_agent_profile_id', 'agent_profile_indirection_absent'),
        ):
            report['dependencies'][name]['saved_reference_absent'] = before['observations'].get(comparison)
        if not before['observations']:
            raise ProposalError('SETTINGS_SCHEMA_UNSUPPORTED')
        if before['counts']['unverified_fields']:
            raise ProposalError('PROPOSAL_FIELDS_UNVERIFIED')
        original = state.strict_json(contents['settings.json'], budget)
        candidate = _simulate(original, budget)
        encoded = json.dumps(candidate, ensure_ascii=False, allow_nan=False,
                             separators=(',', ':')).encode('utf-8')
        if len(encoded) > state.MEMBER_LIMITS['settings.json']:
            raise ProposalError('SIMULATION_LIMIT_EXCEEDED')
        after = state._settings_projection(encoded, budget)
        if (after['counts'].get('unverified_fields') != 0
                or any(after['observations'].get(group) is not True for group, _ in TARGETS)):
            raise ProposalError('SIMULATION_CHECK_FAILED')
        report['simulated_after'] = after
        report['simulation_completed'] = True
        report['preservation']['profile_references_preserved'] = True
        report['preservation']['untargeted_fields_preserved'] = True
        report['status'] = 'review_only'
    except (ProposalError, state.ProjectionError) as error:
        _fail(report, error.code)
    except Exception:
        _fail(report, 'PROPOSAL_FAILED')
    if identities is not None:
        try:
            state._unchanged(root, identities, members, budget)
            report['file_integrity_verified'] = True
            report['preservation']['snapshot_unchanged'] = True
        except state.ProjectionError as error:
            _fail(report, error.code)
        except Exception:
            _fail(report, 'SNAPSHOT_RECHECK_FAILED')
    return report


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        self.exit(2, 'Invalid options. Use --help for the supported review interface.\n')


def main(argv=None):
    parser = SafeArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', required=True, help='Existing private snapshot directory.')
    parser.add_argument('--timeout-seconds', type=float, default=DEFAULT_TIMEOUT_SECONDS,
                        help='Cooperative budget, greater than zero and at most 30 seconds (default 5).')
    parser.add_argument('--json', action='store_true', help='Emit the safe JSON report (the only output format).')
    args = parser.parse_args(argv)
    try:
        _timeout(args.timeout_seconds)
    except ValueError:
        parser.error('invalid budget')
    print(json.dumps(propose_snapshot(args.snapshot, timeout_seconds=args.timeout_seconds), sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
