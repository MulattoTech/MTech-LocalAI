#!/usr/bin/env python3
"""Approve only the pre-reviewed read-only acceptance actions; never change policy."""
import argparse,json,time
from satelligence_probe import BASE,req,save,status
EXPECTED={
 'sequential':[('terminal',{'command':'pwd'}),('terminal',{'command':'git -C /projects/MTerm-CLI rev-parse HEAD'}),('file_editor',{'command':'view','path':'/projects/MTerm-CLI/package.json','view_range':[1,20]})],
 'interrupt':[('terminal',{'command':'pwd'}),('file_editor',{'command':'view','path':'/tmp/satelligence-nonce.txt'}),('terminal',{'command':'git -C /projects/MTerm-CLI rev-parse HEAD'})],
 'failure':[('terminal',{'command':'python3 -c "raise SystemExit(7)"'}),('terminal',{'command':'pwd'})],
}
def supervise(cid,label):
    started=time.monotonic(); approved=set()
    while time.monotonic()-started<240:
        c=req(BASE,'/api/conversations/'+cid,auth=True)
        state=c.get('execution_status')
        if state in ['finished','error','stuck','paused','max_iterations_reached']:
            out=status(cid)
            if state!='finished':raise RuntimeError('Probe did not finish: '+state)
            marker={'sequential':'SATELLIGENCE_TOOLS_FINISHED','failure':'SATELLIGENCE_FAILURE_RECOVERED','interrupt':'SATELLIGENCE_INTERRUPTION_RECOVERED'}[label]
            finals=[str(e.get('content')) for e in out['events'] if e.get('kind')=='MessageEvent' and e.get('source')=='agent']+[str(e.get('action',{}).get('message','')) for e in out['events'] if e.get('tool')=='finish' and e.get('kind')=='ActionEvent']
            observations=[e for e in out['events'] if e.get('kind')=='ObservationEvent' and e.get('tool')!='finish']
            if not finals or marker not in finals[-1] or len(observations)!=len(EXPECTED[label]):raise RuntimeError('Final/observation acceptance failed')
            terminal_codes=[e['exit'] for e in observations if e.get('tool')=='terminal']
            if terminal_codes!=([7,0] if label=='failure' else [0,0]):raise RuntimeError('Unexpected terminal outcomes')
            if label=='interrupt':
                from satelligence_probe import EVIDENCE
                checkpoint=json.loads((EVIDENCE/'interruption-checkpoint.json').read_text(encoding='utf-8-sig'))
                if checkpoint['expected_nonce'] not in finals[-1]:raise RuntimeError('Independent nonce missing from final')
            print(json.dumps({'acceptance':'PASS','conversation':cid,'label':label}),flush=True)
            return
        if state=='waiting_for_confirmation':
            events=req(BASE,f'/api/conversations/{cid}/events/search?limit=100',auth=True)['items']
            actions=[e for e in events if e.get('kind')=='ActionEvent']
            if not 1<=len(actions)<=len(EXPECTED[label]):raise RuntimeError('Unreviewed action count')
            for i,e in enumerate(actions):
                name,fields=EXPECTED[label][i];a=e.get('action') or {}
                if e.get('tool_name')!=name or any(a.get(k)!=v for k,v in fields.items()):
                    raise RuntimeError('Unreviewed action: '+json.dumps(e))
                if name=='terminal' and (a.get('is_input') or a.get('reset')):raise RuntimeError('Unexpected terminal mode')
                if name=='file_editor' and any(a.get(k) not in [None,False,''] for k in ['file_text','old_str','new_str','insert_line']):raise RuntimeError('Unexpected file mutation')
            last=actions[-1]
            if last['id'] not in approved:
                print(json.dumps({'reviewed':last['id'],'action':last['action']}),flush=True)
                req(BASE,f'/api/conversations/{cid}/events/respond_to_confirmation',{'accept':True,'reason':'Exact pre-reviewed supervised acceptance action authorized by user; no policy change.'},auth=True)
                approved.add(last['id'])
        time.sleep(2)
    req(BASE,f'/api/conversations/{cid}/pause',{},auth=True)
    raise RuntimeError('Probe execution budget expired; paused')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cid');p.add_argument('label',choices=EXPECTED);a=p.parse_args();supervise(a.cid,a.label)
