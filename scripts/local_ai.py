"""Hidden desktop launcher for the local-only LM Studio deployment."""
from __future__ import annotations
import argparse
import ctypes
import json
import msvcrt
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


def models() -> list[dict]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(BASE + '/api/v1/models', timeout=8) as response:
        return json.load(response).get('models', [])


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
    instances = [i for m in existing if m.get('type') == 'llm' for i in m.get('loaded_instances', [])]
    ids = {i.get('id') or i.get('identifier') for i in instances}
    if CONFIG['identifier'] in ids or any(m.get('key') == CONFIG['model_key'] and m.get('loaded_instances') for m in existing):
        return
    if instances:
        raise RuntimeError('Another LLM is already loaded. Unload it in LM Studio before starting this model; no existing model was stopped.')
    ensure_memory_headroom()
    load_args = ['load', CONFIG['model_key'], '--gpu', 'max', '--context-length',
                 str(CONFIG['context_length']), '--parallel', '1',
                 '--identifier', CONFIG['identifier'], '-y']
    # The CLI only applies an idle eviction timer when --ttl is passed.
    # A null TTL keeps the model resident until explicitly unloaded.
    if CONFIG.get('ttl_seconds') is not None:
        load_args.extend(['--ttl', str(CONFIG['ttl_seconds'])])
    run_cli(*load_args, timeout=240)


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
