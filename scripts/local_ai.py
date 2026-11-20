"""Hidden desktop launcher for the local-only LM Studio deployment."""
from __future__ import annotations
import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.state'
CONFIG = json.loads((ROOT / 'config/deployment.json').read_text(encoding='utf-8-sig'))
LMS = Path.home() / '.lmstudio/bin/lms.exe'
APP = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/LM Studio/LM Studio.exe'
BASE = f"http://127.0.0.1:{int(CONFIG['port'])}"
FLAGS = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
INVENTORY_ERROR = 'LM Studio model inventory could not be verified. Inspect LM Studio before trying again.'


def run_cli(*args: str, timeout: int = 180, required: bool = True) -> str:
    result = subprocess.run([str(LMS), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout,
                            creationflags=FLAGS)
    with (STATE / 'launcher.log').open('a', encoding='utf-8') as log:
        log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} lms {' '.join(args)}\n")
        log.write(result.stdout + result.stderr + '\n')
    if required and result.returncode:
        raise RuntimeError(f"LM Studio command failed: {' '.join(args)}\n{result.stderr[-1500:] or result.stdout[-1500:]}")
    return result.stdout


def inventory_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(INVENTORY_ERROR)
        result[key] = value
    return result


def inventory_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(INVENTORY_ERROR)
    return value


def models() -> list[dict]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(BASE + '/api/v1/models', timeout=8) as response:
        try:
            payload = json.load(response, object_pairs_hook=inventory_object,
                                parse_float=inventory_number, parse_constant=inventory_number)
        except (ValueError, RecursionError):
            raise ValueError(INVENTORY_ERROR) from None
    if not isinstance(payload, dict) or not isinstance(payload.get('models'), list):
        # Do not retry malformed evidence as a cold-start transport failure.
        raise ValueError(INVENTORY_ERROR)
    return payload['models']


def managed_model_ready(inventory: list[dict]) -> bool:
    """Allow reuse or a new load from verified inventory; refuse uncertain state."""
    if not isinstance(inventory, list):
        raise ValueError(INVENTORY_ERROR)
    keys, identifiers = set(), set()
    managed = None
    selected = None
    loaded_llms = []
    for model in inventory:
        if (not isinstance(model, dict) or not isinstance(model.get('key'), str)
                or not model['key'] or model.get('type') not in ('llm', 'embedding', 'decision')
                or not isinstance(model.get('loaded_instances'), list)):
            raise ValueError(INVENTORY_ERROR)
        if model['key'] in keys:
            raise ValueError(INVENTORY_ERROR)
        keys.add(model['key'])
        if model['key'] == CONFIG['model_key']:
            managed = model
            if model['type'] != 'llm':
                raise RuntimeError('The configured model key does not identify an LLM in the native inventory. '
                                   'Inspect LM Studio before retrying.')
        for instance in model['loaded_instances']:
            if (not isinstance(instance, dict) or not isinstance(instance.get('id'), str)
                    or not instance['id'] or not isinstance(instance.get('config', {}), dict)):
                raise ValueError(INVENTORY_ERROR)
            if instance['id'] in identifiers:
                raise ValueError(INVENTORY_ERROR)
            identifiers.add(instance['id'])
            if instance['id'] == CONFIG['identifier']:
                selected = (model, instance)
            if model['type'] == 'llm':
                loaded_llms.append(instance)
    if managed is not None and len(managed['loaded_instances']) > 1:
        raise RuntimeError('Multiple instances of the managed model are loaded; the managed state is ambiguous. '
                           'Keep one explicitly selected instance before retrying; no existing model was stopped.')
    if selected is not None:
        model, instance = selected
        if model['key'] != CONFIG['model_key'] or model['type'] != 'llm':
            raise RuntimeError('The managed model alias belongs to a different model. Inspect LM Studio; '
                               'no automatic unload or reload was attempted.')
        profile = instance.get('config', {})
        fields = ('context_length', 'parallel')
        if any(type(profile.get(field)) is not int or profile[field] <= 0 for field in fields):
            raise RuntimeError('The managed model profile could not be verified: context length and parallel '
                               'sessions are required. Inspect LM Studio before retrying; '
                               'no automatic unload or reload was attempted.')
        if any(profile[field] != CONFIG[field] for field in fields):
            raise RuntimeError('The loaded managed model profile differs from the tracked context or parallel '
                               'settings. Unload it explicitly before retrying; '
                               'no automatic unload or reload was attempted.')
        # Reuse does not load another model; separately identified LLMs are preserved.
        return True
    if managed is not None and managed['loaded_instances']:
        raise RuntimeError('The managed model is loaded under a different alias. Unload it explicitly in '
                           'LM Studio before retrying; no existing model was stopped.')
    if loaded_llms:
        raise RuntimeError('Another LLM is already loaded. Unload it in LM Studio before starting this model; '
                           'no existing model was stopped.')
    return False


class MemoryStatus(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong),
                ('total_physical', ctypes.c_ulonglong), ('available_physical', ctypes.c_ulonglong),
                ('total_pagefile', ctypes.c_ulonglong), ('available_pagefile', ctypes.c_ulonglong),
                ('total_virtual', ctypes.c_ulonglong), ('available_virtual', ctypes.c_ulonglong),
                ('available_extended_virtual', ctypes.c_ulonglong)]


def available_ram_gib() -> float:
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise RuntimeError('Cannot verify available system memory; the model was not loaded.')
    return status.available_physical / (1024 ** 3)


def ensure_memory_headroom() -> None:
    available = available_ram_gib()
    required = float(CONFIG['minimum_available_ram_gib'])
    if available < required:
        raise RuntimeError(f'Only {available:.1f} GiB of system RAM is available. This local model requires '
                           f'at least {required:.0f} GiB free before loading. Close unneeded applications '
                           'and try again. No running applications were stopped.')


def start() -> None:
    manifest = json.loads((ROOT / 'config/model-manifest.json').read_text(encoding='utf-8-sig'))
    target = Path.home() / '.lmstudio/models' / manifest['repository'] / manifest['files'][0]['rfilename']
    if not LMS.is_file() or not APP.is_file():
        raise RuntimeError('LM Studio is not installed. See README.md for setup instructions.')
    if not target.is_file() or target.stat().st_size != manifest['files'][0]['size']:
        raise RuntimeError('The model download is missing or incomplete. Run scripts/Download-Model.ps1 first.')
    subprocess.Popen([str(APP)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=FLAGS)
    # A cold GUI start takes longer than process creation. Do not race the CLI against it.
    deadline = time.monotonic() + 60
    last_error = None
    while time.monotonic() < deadline:
        try:
            run_cli('server', 'start', '--bind', '127.0.0.1', '--port', str(CONFIG['port']), timeout=12)
            existing = models()
            break
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            last_error = error
            time.sleep(2)
    else:
        raise RuntimeError(f'LM Studio did not become ready: {last_error}')
    if managed_model_ready(existing):
        return
    ensure_memory_headroom()
    load_args = ['load', CONFIG['model_key'], '--gpu', CONFIG['gpu'], '--context-length',
                 str(CONFIG['context_length']), '--parallel', str(CONFIG['parallel']),
                 '--identifier', CONFIG['identifier'], '-y']
    # The CLI only applies an idle eviction timer when --ttl is passed.
    # A null TTL keeps the model resident until explicitly unloaded.
    if CONFIG.get('ttl_seconds') is not None:
        load_args.extend(['--ttl', str(CONFIG['ttl_seconds'])])
    run_cli(*load_args, timeout=240)
    if not managed_model_ready(models()):
        raise RuntimeError('The managed model was not confirmed loaded after the load command. '
                           'Inspect LM Studio before retrying; no automatic unload or reload was attempted.')


def stop() -> None:
    # Unload only this deployment's model, including a GUI-created instance.
    loaded = json.loads(run_cli('ps', '--json', timeout=30))
    owned = [m for m in loaded if m.get('path') == CONFIG['model_path']]
    for model in owned:
        run_cli('unload', model['identifier'], timeout=60)
    remaining = json.loads(run_cli('ps', '--json', timeout=30))
    if any(m.get('path') == CONFIG['model_path'] for m in remaining):
        raise RuntimeError('The managed model is still loaded; GPU release was not confirmed.')
    if not remaining:
        run_cli('server', 'stop', timeout=30)
    if not args.console:
        message = 'The managed local model is unloaded. LM Studio may remain open without a model.'
        if remaining:
            message += '\nOther models remain loaded; they were not changed.'
        ctypes.windll.user32.MessageBoxW(0, message, 'M-TechLabs Local AI', 64)


if __name__ == '__main__':
    import msvcrt

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['start', 'stop'])
    parser.add_argument('--console', action='store_true', help='Print errors instead of showing a dialog.')
    args = parser.parse_args()
    STATE.mkdir(exist_ok=True)
    try:
        lock = (STATE / 'launcher.lock').open('a+b')
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        (start if args.action == 'start' else stop)()
        if args.console:
            print(f'{args.action.upper()}_OK')
    except Exception as error:
        with (STATE / 'launcher.log').open('a', encoding='utf-8') as log:
            log.write(f'ERROR: {error}\n')
        if args.console:
            print(f'ERROR: {error}', file=sys.stderr)
        else:
            ctypes.windll.user32.MessageBoxW(0, f'{error}\n\nDetails: {STATE / "launcher.log"}', 'Local AI needs attention', 16)
        raise SystemExit(1)
