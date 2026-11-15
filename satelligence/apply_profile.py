#!/usr/bin/env python3
"""Apply the measured local-Qwen profile to one explicitly named Canvas target."""
import argparse,copy,json,pathlib,subprocess,urllib.request
TARGETS={'legacy':('mtech-qwen-agent-canvas','http://127.0.0.1:18330','http://host.docker.internal:1234/v1'),'isolated':('satelligence-worker','http://127.0.0.1:18331','http://10.254.250.2:8080/v1')}
def apply(target,evidence):
    container,endpoint,model_url=TARGETS[target]
    key=subprocess.check_output(['docker','exec',container,'cat','/home/openhands/.openhands/agent-canvas/api-key.txt'],text=True,timeout=15).strip()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def request(method,body=None):
        r=urllib.request.Request(endpoint+'/api/settings',data=json.dumps(body).encode() if body is not None else None,method=method,headers={'Content-Type':'application/json','X-Session-API-Key':key})
        with opener.open(r,timeout=20) as response:return json.load(response)
    before=request('GET');folder=pathlib.Path(evidence).resolve();folder.mkdir(parents=True,exist_ok=True)
    path=folder/(target+'-profile-before.private.json')
    if not path.exists():path.write_text(json.dumps(before,indent=2)+'\n',encoding='utf-8')
    a=copy.deepcopy(before['agent_settings'])
    a['llm'].update(model='openai/mtech-local',base_url=model_url,api_key='local-llm',api_mode='chat',max_input_tokens=24576,max_output_tokens=4096,max_message_chars=8000,reasoning_effort='low',native_tool_calling=True,num_retries=1,temperature=0,stream=False,caching_prompt=False,timeout=180,litellm_extra_body={},capability_overrides={'supports_reasoning_effort':True,'supports_sampling_params':True})
    a.update(tools=[{'name':'terminal'},{'name':'file_editor'}],enable_classify_and_switch_llm_tool=False,tool_concurrency_limit=1)
    a['condenser'].update(enabled=True,max_tokens=12000,max_size=20,keep_first=2,hard_context_reset_max_retries=2)
    if a['condenser'].get('llm'):a['condenser']['llm'].update(a['llm'],usage_id='condenser')
    a['agent_context'].update(load_user_skills=False,load_public_skills=False,load_project_skills=False,load_memory=False)
    request('PATCH',{'agent_settings_diff':a,'conversation_settings_diff':{'max_iterations':8,'confirmation_mode':True}})
    after=request('GET');llm=after['agent_settings']['llm']
    for k in ['model','base_url','api_mode','max_input_tokens','max_output_tokens','reasoning_effort','max_message_chars','native_tool_calling']:
        if llm[k]!=a['llm'][k]:raise RuntimeError('Profile readback differs: '+k)
    if after['conversation_settings']['confirmation_mode'] is not True:raise RuntimeError('Confirmation safeguard was not retained')
    safe={'target':target,'model':llm['model'],'api_mode':llm['api_mode'],'context':llm['max_input_tokens'],'output':llm['max_output_tokens'],'condenser_tokens':after['agent_settings']['condenser']['max_tokens'],'confirmation_mode':True}
    (folder/(target+'-profile-after.json')).write_text(json.dumps(safe,indent=2)+'\n',encoding='utf-8');print(json.dumps(safe))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('target',choices=TARGETS);p.add_argument('--evidence',required=True);a=p.parse_args();apply(a.target,a.evidence)
