"""Read-only filename/size inventory. Never reads credentials or deletes anything."""
from __future__ import annotations
import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'site-packages',
        'windows', '$recycle.bin', 'system volume information', 'winsxs',
        '.codex', '.gemini', '.claude', '.antigravity', '.antigravity-ide',
        '.vscode', '.vscode-shared', '.desktop-commander-device',
        'steamapps', 'epic games', 'cache_storage', 'code cache',
        'service worker', 'browsermetrics', '.next', 'coverage'}
EXTENSIONS = {'.gguf', '.ggml', '.safetensors'}
APP_NAMES = {'ollama', '.ollama', '.lmstudio', 'lm studio', 'gpt4all',
             'koboldcpp', 'text-generation-webui', 'msty', 'jan',
             'anythingllm', 'localai', 'llama.cpp'}

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', action='store_true', help='Print counts, not the full private path inventory.')
    args = parser.parse_args()
    start = time.monotonic()
    result: dict = {'roots': [], 'skipped_directory_names': sorted(SKIP),
                    'models': [], 'app_directories': [], 'legacy_installers': [], 'errors': [],
                    'directories_scanned': 0, 'scope': 'Accessible Windows filesystems; no archive/WSL/VHD contents.'}
    for drive in ('C:\\', 'D:\\', 'E:\\', 'H:\\'):
        if not Path(drive).exists():
            continue
        result['roots'].append(drive)
        def err(error: OSError) -> None:
            result['errors'].append({'path': error.filename, 'errno': error.errno})
        for current, dirs, files in os.walk(drive, topdown=True, onerror=err, followlinks=False):
            result['directories_scanned'] += 1
            kept = []
            for name in dirs:
                path = Path(current) / name
                if name.lower() in APP_NAMES:
                    result['app_directories'].append(str(path))
                if name.lower() in SKIP:
                    continue
                try:
                    if path.is_junction() or path.is_symlink():
                        continue
                except OSError:
                    continue
                kept.append(name)
            dirs[:] = kept
            for name in files:
                path = Path(current) / name
                lower = name.lower()
                if lower.startswith(('ollama', 'gpt4all', 'koboldcpp')) and path.suffix.lower() in {'.exe', '.msi', '.zip'}:
                    result['legacy_installers'].append(str(path))
                if path.suffix.lower() not in EXTENSIONS:
                    continue
                try:
                    st = path.stat()
                    result['models'].append({'path': str(path), 'bytes': st.st_size})
                except OSError as error:
                    err(error)
    result['duration_seconds'] = round(time.monotonic() - start, 2)
    state = ROOT / '.state'
    state.mkdir(exist_ok=True)
    result['recorded_local_time'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    target = state / ('model-inventory-' + time.strftime('%Y%m%d-%H%M%S') + '.json')
    target.write_text(json.dumps(result, indent=2), encoding='utf-8')
    if args.summary:
        summary = {key: result[key] for key in ('roots', 'directories_scanned', 'duration_seconds', 'scope')}
        summary.update(models=len(result['models']), app_directory_matches=len(result['app_directories']),
                       legacy_installers=len(result['legacy_installers']), errors=len(result['errors']), report=str(target))
        print(json.dumps(summary, indent=2), flush=True)
    else:
        print(json.dumps(result, indent=2), flush=True)

if __name__ == '__main__':
    main()
