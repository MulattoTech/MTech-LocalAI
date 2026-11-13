"""Bounded local smoke tests. No external APIs and no arbitrary generated-code execution."""
from __future__ import annotations
import ast
import json
from pathlib import Path
import re
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT/'config/deployment.json').read_text(encoding='utf-8-sig'))
BASE = f"http://127.0.0.1:{CONFIG['port']}"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(prompt: str, *, reasoning: str | None = None, limit: int = 512) -> dict:
    payload = {'model': CONFIG['identifier'], 'input': prompt,
               'reasoning': reasoning or CONFIG['reasoning'], 'temperature': CONFIG['temperature'], 'top_p': CONFIG.get('top_p', 0.95),
               'top_k': 20, 'min_p': 0, 'repeat_penalty': 1,
               'max_output_tokens': limit, 'store': False, 'stream': False}
    req = urllib.request.Request(BASE+'/api/v1/chat', json.dumps(payload).encode(),
                                 {'Content-Type': 'application/json'})
    started = time.perf_counter()
    with OPENER.open(req, timeout=120) as response:
        data = json.load(response)
    data['wall_seconds'] = round(time.perf_counter()-started, 3)
    data['answer'] = '\n'.join(item.get('content', '') for item in data.get('output', []) if item.get('type') == 'message').strip()
    return data


def validate_clamp(answer: str) -> bool:
    code = re.sub(r'^```(?:python)?\s*|\s*```$', '', answer.strip())
    tree = ast.parse(code)
    # A deliberately tiny arithmetic-only language, not a general Python sandbox.
    allowed = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return,
               ast.Call, ast.Name, ast.Load, ast.Constant)
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef): return False
    fn = tree.body[0]
    if fn.name != 'clamp' or fn.decorator_list or len(fn.body) != 1: return False
    if [a.arg for a in fn.args.args] != ['value', 'low', 'high']: return False
    if fn.args.defaults or fn.args.kw_defaults or fn.args.vararg or fn.args.kwarg or fn.args.kwonlyargs: return False
    for node in ast.walk(tree):
        if not isinstance(node, allowed): return False
        if isinstance(node, ast.Name) and node.id not in {'clamp', 'value', 'low', 'high', 'min', 'max'}: return False
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in {'min','max'}): return False
    namespace = {'__builtins__': {}, 'min': min, 'max': max}
    exec(compile(tree, '<validated-arithmetic-function>', 'exec'), namespace)
    return all(namespace['clamp'](*args) == expected for args, expected in [((-5,0,10),0),((7,0,10),7),((20,0,10),10),((4,4,4),4)])


def main() -> None:
    cases = [
        ('addition-1', 'What is 4+4? Reply with only the number.', lambda x: x == '8'),
        ('addition-2', 'Add four and four. Reply with only the number.', lambda x: x == '8'),
        ('multiplication', 'Calculate 17 * 23. Reply with only the integer.', lambda x: x == '391'),
        ('decimal-comparison', 'Which number is greater: 9.11 or 9.9? Reply with only the greater number.', lambda x: x == '9.9'),
        ('logic', 'All ravens are birds. Some birds are red. Does it logically follow that all ravens are red? Reply only yes or no.', lambda x: x.lower().rstrip('.') == 'no'),
        ('json', 'Return only JSON with exactly two keys: answer (the integer result of 4+4) and verified (boolean true). No markdown.', lambda x: json.loads(x) == {'answer':8,'verified':True}),
        ('code-reading', 'What is the Python value of sorted(set([3, 1, 3, 2]))? Reply with only the list.', lambda x: ast.literal_eval(x) == [1,2,3]),
        ('code-generation', 'Write only a Python function def clamp(value, low, high): returning value clamped to the inclusive bounds low and high. Use exactly one return statement with min and max. No annotations, markdown, docstring, imports, or other statements.', validate_clamp),
    ]
    report = {'model': CONFIG['model_key'], 'reasoning': CONFIG['reasoning'], 'context_length':CONFIG['context_length'], 'tests': [], 'scope': 'Small smoke suite, not a frontier-model quality benchmark.'}
    try:
        warmup=request('Reply with only OK.',limit=128)
        report['warmup']={k:warmup.get(k) for k in ['answer','stats','wall_seconds']}
        for name, prompt, validator in cases:
            entry={'name':name}
            try:
                result=request(prompt)
                entry.update({k:result.get(k) for k in ['answer','stats','wall_seconds']})
                entry['passed']=bool(validator(result['answer'])) and (CONFIG['reasoning'] != 'off' or not result.get('stats',{}).get('reasoning_output_tokens',0))
            except Exception as error:
                entry.update(passed=False,error=str(error))
            report['tests'].append(entry)
            print(json.dumps(entry),flush=True)
    finally:
        report['passed']=sum(bool(t.get('passed')) for t in report['tests'])
        report['total']=len(cases)
        (ROOT/'.state').mkdir(exist_ok=True)
        report['recorded_local_time'] = time.strftime('%Y-%m-%dT%H:%M:%S')
        serialized = json.dumps(report,indent=2)
        (ROOT/'.state/smoke-results.json').write_text(serialized,encoding='utf-8')
        (ROOT/'.state'/('smoke-'+time.strftime('%Y%m%d-%H%M%S')+'.json')).write_text(serialized,encoding='utf-8')
    print(f"RESULT: {report['passed']}/{report['total']}",flush=True)
    if report['passed'] != report['total']: raise SystemExit(1)

if __name__ == '__main__': main()
