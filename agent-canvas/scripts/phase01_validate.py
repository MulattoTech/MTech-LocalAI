#!/usr/bin/env python3
"""Audited bounded Phase 01 actions, executed only inside the isolated container."""
import argparse,base64,hashlib,json,os,pathlib,signal,subprocess,time
ROOT=pathlib.Path('/projects/MTerm-CLI')
OUT=pathlib.Path('/tmp/satelligence-phase01')
EXPECTED='15dd5de8387507774f6471e4b34d108a492393dc'
def capture(*args):
    return subprocess.check_output(args,cwd=ROOT,text=True,timeout=30).strip()
def hashes():
    return {p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['package.json','package-lock.json','npm-shrinkwrap.json']}
def verify_source():
    if capture('git','rev-parse','HEAD')!=EXPECTED:raise RuntimeError('Unexpected base revision')
    if capture('git','status','--porcelain'):raise RuntimeError('Checkout is not clean')
    pkg=json.loads((ROOT/'package.json').read_text());expected=pkg['dependencies']['@modelcontextprotocol/server']
    if expected!='https://raw.githubusercontent.com/MulattoTech/MTerm-CLI/8e6f2336d995b5c1cb5ff044071ed186cce03567/vendor/modelcontextprotocol-server/server-2.3.0-mterm.1.tgz':raise RuntimeError('Remote source changed')
    tar=(ROOT/'vendor/modelcontextprotocol-server/server-2.3.0-mterm.1.tgz').read_bytes()
    digest='sha512-'+base64.b64encode(hashlib.sha512(tar).digest()).decode()
    for p in ['package-lock.json','npm-shrinkwrap.json']:
        lock=json.loads((ROOT/p).read_text());entry=lock['packages']['node_modules/@modelcontextprotocol/server']
        if entry['integrity']!=digest or entry['resolved']!=expected:raise RuntimeError('Integrity mismatch')
    if capture('npm','config','get','strict-ssl')!='true':raise RuntimeError('TLS verification disabled')
    if capture('npm','config','get','registry')!='https://registry.npmjs.org/':raise RuntimeError('Unexpected registry')
def run(name,argv,timeout):
    OUT.mkdir(exist_ok=True);start=time.monotonic();before=hashes();timed_out=False
    with (OUT/(name+'.log')).open('w') as f:
        p=subprocess.Popen(argv,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,start_new_session=True,env={**os.environ,'NODE_OPTIONS':'--max-old-space-size=2048'})
        try:code=p.wait(timeout)
        except subprocess.TimeoutExpired:
            timed_out=True;os.killpg(p.pid,signal.SIGTERM)
            try:code=p.wait(5)
            except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);code=p.wait()
    after=hashes();r={'name':name,'argv':argv,'exit_code':code,'timed_out':timed_out,'seconds':round(time.monotonic()-start,2),'head':capture('git','rev-parse','HEAD'),'lockfiles_unchanged':before==after,'hashes':after,'git_status':capture('git','status','--porcelain')}
    (OUT/(name+'.json')).write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r),flush=True)
    print('\n'.join((OUT/(name+'.log')).read_text(errors='replace').splitlines()[-45:]),flush=True)
    if before!=after:raise RuntimeError('Manifest/lock changed')
    return code
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['install','build','check','focused','full']);a=p.parse_args();verify_source()
    if a.mode=='install':
        ver=capture('npm','--version');args=['npm','ci','--ignore-scripts']
        if int(ver.split('.')[0])>=12:args+=['--allow-remote=root']
        args+=['--no-audit','--no-fund','--prefer-offline','--no-progress']
        code=run('install',args,480)
        if code==0:code=run('npm-ls',['npm','ls','--all'],60)
    elif a.mode=='build':code=run('build',['npm','run','build'],300)
    elif a.mode=='check':code=run('check',['npm','run','check'],900)
    elif a.mode=='focused':code=run('focused',['node','--test','--test-concurrency=1',*['tests/'+x+'.test.mjs' for x in ['git','git-boundaries','git-no-lazy-fetch','git-worktree-mcp','orchestration','npm-runtime']]],360)
    else:code=run('full',['node','--test','--test-concurrency=1',*[str(x.relative_to(ROOT)) for x in sorted((ROOT/'tests').glob('*.test.mjs'))]],900)
    raise SystemExit(code)
