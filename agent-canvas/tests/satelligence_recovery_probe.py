#!/usr/bin/env python3
"""Create a nonce-backed interruption probe; the nonce is not supplied to the model."""
import json,subprocess,uuid
from satelligence_probe import BASE,req,save,configured
nonce='satelligence-'+uuid.uuid4().hex
subprocess.run(['docker','exec','-i','mtech-qwen-agent-canvas','python','-c','import pathlib,sys; pathlib.Path("/tmp/satelligence-nonce.txt").write_text(sys.stdin.read())'],input=nonce+'\n',text=True,check=True,timeout=15)
settings=req(BASE,'/api/settings',auth=True)
prompt='Read-only interruption recovery test. First use terminal to run exactly pwd. After its observation use file_editor view on /tmp/satelligence-nonce.txt. Then use terminal to run exactly git -C /projects/MTerm-CLI rev-parse HEAD. Do not combine steps, modify files, or repeat completed actions. Finish with the exact observed nonce and Git SHA and the marker SATELLIGENCE_INTERRUPTION_RECOVERED.'
b={'workspace':{'kind':'LocalWorkspace','working_dir':'/projects/MTerm-CLI'},'agent_settings':configured(settings),'max_iterations':8,'stuck_detection':True,'autotitle':False,'confirmation_policy':{'kind':'AlwaysConfirm'},'initial_message':{'role':'user','content':[{'type':'text','text':prompt}],'run':True},'tags':{'project':'satelligence','test':'interrupt'}}
c=req(BASE,'/api/conversations',b,auth=True)
save('interruption-checkpoint.json',{'conversation':c['id'],'expected_nonce':nonce,'expected_head':'15dd5de8387507774f6471e4b34d108a492393dc','milestone':'created'})
print(json.dumps({'conversation':c['id'],'expected_nonce_sha256':__import__('hashlib').sha256(nonce.encode()).hexdigest()}))
