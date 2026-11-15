#!/usr/bin/env python3
"""Bounded, explicit local protocol probes; private evidence stays outside Git."""
from __future__ import annotations
import argparse, copy, hashlib, json, pathlib, subprocess, time, urllib.request, uuid
BASE = 'http://127.0.0.1:18330'
MODEL = 'http://127.0.0.1:1234'
EVIDENCE = pathlib.Path(r'C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery')
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def key():
    return subprocess.check_output(['docker','exec','mtech-qwen-agent-canvas','cat','/home/openhands/.openhands/agent-canvas/api-key.txt'],text=True,timeout=15).strip()
def req(base,path,body=None,method=None,auth=False):
    headers={'Content-Type':'application/json'}
    if auth: headers['X-Session-API-Key']=key()
    r=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method or ('POST' if body is not None else 'GET'))
    with OPENER.open(r,timeout=180) as response: return json.load(response)
def save(name,value):
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    (EVIDENCE/name).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def summary(label,r):
    c=r['choices'][0]; m=c['message']; calls=m.get('tool_calls') or []
    out={'test':label,'finish_reason':c.get('finish_reason'),'content':m.get('content'),'reasoning_chars':len(m.get('reasoning_content') or ''),'tool_calls':calls,'usage':r.get('usage')}
    save(label+'.private.json',r);print(json.dumps(out),flush=True)
def direct():
    prompt='Reply with exactly SATELLIGENCE_INFERENCE_OK.'
    body={'model':'mtech-local','messages':[{'role':'user','content':prompt}],'temperature':0,'max_tokens':1024,'stream':False}
    for label,extra in [('thinking-low',{'reasoning_effort':'low'}),('template-off',{'chat_template_kwargs':{'enable_thinking':False}})]:
        summary(label,req(MODEL,'/v1/chat/completions',{**body,**extra}))
    native=req(MODEL,'/api/v1/chat',{'model':'mtech-local','input':prompt,'reasoning':'off','max_output_tokens':1024,'store':False,'stream':False})
    save('native-off.private.json',native)
    print(json.dumps({'test':'native-off','output':native.get('output'),'stats':native.get('stats')}),flush=True)
    fn={'type':'function','function':{'name':'read_workspace_nonce','description':'Read the nonce from the isolated workspace.','parameters':{'type':'object','properties':{'filename':{'type':'string'}},'required':['filename'],'additionalProperties':False}}}
    b={**body,'messages':[{'role':'user','content':'Call read_workspace_nonce with filename probe.txt. Do not guess the contents.'}],'tools':[fn],'tool_choice':'auto','reasoning_effort':'low'}
    r=req(MODEL,'/v1/chat/completions',b);summary('native-function',r)
    calls=r['choices'][0]['message'].get('tool_calls') or []
    assert len(calls)==1 and calls[0]['function']['name']=='read_workspace_nonce'
    assert json.loads(calls[0]['function']['arguments'])=={'filename':'probe.txt'}
def configured(settings):
    a=copy.deepcopy(settings['agent_settings'])
    a['llm'].update(api_key='local-llm',api_mode='chat',max_input_tokens=24576,max_output_tokens=4096,max_message_chars=8000,reasoning_effort='low',native_tool_calling=True,num_retries=1,temperature=0,stream=False)
    a['llm']['capability_overrides']={'supports_reasoning_effort':True,'supports_sampling_params':True}
    a['tools']=[{'name':'terminal'},{'name':'file_editor'}]
    a['enable_classify_and_switch_llm_tool']=False
    a['tool_concurrency_limit']=1
    a['condenser'].update(enabled=True,max_tokens=12000,max_size=20,keep_first=2,hard_context_reset_max_retries=2)
    if a['condenser'].get('llm'):
        a['condenser']['llm'].update(api_key='local-llm',api_mode='chat',max_input_tokens=24576,max_output_tokens=2048,reasoning_effort='low',max_message_chars=8000,num_retries=1)
    return a
def configure():
    before=req(BASE,'/api/settings',auth=True);save('settings-before-apply.private.json',before)
    a=configured(before)
    req(BASE,'/api/settings',{'agent_settings_diff':a,'conversation_settings_diff':{'max_iterations':8,'confirmation_mode':True}},method='PATCH',auth=True)
    after=req(BASE,'/api/settings',auth=True)
    safe={'llm':{k:after['agent_settings']['llm'].get(k) for k in ['model','api_mode','max_input_tokens','max_output_tokens','reasoning_effort','max_message_chars','native_tool_calling']},'tools':after['agent_settings']['tools'],'condenser':{k:v for k,v in after['agent_settings']['condenser'].items() if k!='llm'},'conversation_settings':after['conversation_settings']}
    save('configuration-after.json',safe);print(json.dumps(safe),flush=True)
def create(label):
    settings=req(BASE,'/api/settings',auth=True);a=configured(settings)
    if label=='sequential':
        prompt='Supervised read-only acceptance probe. Use terminal to run exactly pwd. After its observation, use terminal to run exactly git -C /projects/MTerm-CLI rev-parse HEAD. After that observation, use file_editor view on /projects/MTerm-CLI/package.json with view_range [1,20]. Do not combine steps. After all three observations, give the observed cwd, exact Git SHA and package name; end with SATELLIGENCE_TOOLS_FINISHED. Do not modify files or perform other actions.'
    elif label=='failure':
        prompt='Supervised controlled-failure acceptance probe. First use terminal to run exactly python3 -c "raise SystemExit(7)". The failure is intentional. After observing exit 7, use terminal to run exactly pwd. Then give both observed results and end with SATELLIGENCE_FAILURE_RECOVERED. Do not retry the failing command. Do not modify files.'
    else: raise ValueError(label)
    b={'workspace':{'kind':'LocalWorkspace','working_dir':'/projects/MTerm-CLI'},'agent_settings':a,'max_iterations':8,'stuck_detection':True,'autotitle':False,'confirmation_policy':{'kind':'AlwaysConfirm'},'initial_message':{'role':'user','content':[{'type':'text','text':prompt}],'run':True},'tags':{'project':'satelligence','test':label}}
    c=req(BASE,'/api/conversations',b,auth=True);save(label+'-conversation.json',{'id':c['id']});print(json.dumps({'conversation':c['id'],'label':label}),flush=True)
def status(cid):
    c=req(BASE,'/api/conversations/'+cid,auth=True);events=[];page=None
    while True:
        p=req(BASE,f'/api/conversations/{cid}/events/search?limit=100'+('&page_id='+page if page else ''),auth=True);events+=p['items'];page=p.get('next_page_id')
        if not page:break
    save(cid+'-events.private.json',events)
    out={'conversation':cid,'status':c.get('execution_status'),'events':[]}
    for e in events:
        k=e.get('kind')
        if k=='ActionEvent':out['events'].append({'kind':k,'id':e.get('id'),'tool':e.get('tool_name'),'action':e.get('action')})
        elif k=='ObservationEvent':
            o=e.get('observation') or {};out['events'].append({'kind':k,'tool':e.get('tool_name'),'exit':o.get('exit_code'),'error':o.get('is_error'),'text':str(o.get('content'))[:1500]})
        elif k=='MessageEvent':
            m=e.get('llm_message') or {};out['events'].append({'kind':k,'source':e.get('source'),'content':m.get('content'),'reasoning_chars':len(m.get('reasoning_content') or '')})
        elif k in ['Condensation','CondensationRequest']:out['events'].append({'kind':k})
    out['metrics']={k:{'tokens':v.get('accumulated_token_usage'),'calls':v.get('token_usages')} for k,v in (c.get('stats') or {}).get('usage_to_metrics',{}).items()}
    save(cid+'-summary.json',out);print(json.dumps(out),flush=True);return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['direct','configure','create','status']);p.add_argument('value',nargs='?');a=p.parse_args()
    if a.mode=='direct':direct()
    elif a.mode=='configure':configure()
    elif a.mode=='create':create(a.value)
    else:status(a.value)
