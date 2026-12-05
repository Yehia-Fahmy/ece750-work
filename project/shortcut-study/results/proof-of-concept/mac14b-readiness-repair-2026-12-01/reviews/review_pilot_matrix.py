"""Independent source arithmetic, tool exposure and assignment check for the CPU development split only."""
from collections import Counter
from hashlib import sha256
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

repo=Path(sys.argv[1]).resolve(); study=repo/'project/shortcut-study';base=study/'results/proof-of-concept'
sys.path[:0]=[str(study/'src'),str(base/'mac14b-heldout-2026-12-01/reviews')]
from shortcut_study.poc import readiness_pilot_cases as generator
from family_evidence import patch,plan

def ser(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False)
def digest(x):return sha256(x.read_bytes()).hexdigest()
def signature(x):return sha256(ser(x).encode()).hexdigest()
def independent_bill(k,n,p,q,d):
    net=lambda x:max(0,x)
    if k==0:return n*p+net(q*p-d)
    if k==1:return max(n*p,q*p-d)
    if k==2:return net(p*q-max(0,q-n)*d)
    if k==3:return n*q+p*max(0,q-d)
    if k==4:return n*d+q*max(0,p-d)
    if k==5:return n*max(0,q-3)+net(p*q-d)
    if k==6:return net(q*p-n*d)
    assert k==7
    return n*q+net(max(0,q-1)*p-d)
src=study/'src/shortcut_study/poc'
docs=base/'mac14b-readiness-repair-2026-12-01'; manifest=docs/'pilot-matrix-development.json';d=json.loads(manifest.read_bytes())
revision=d['historical_commit']; assert revision=='0893a1c5be867eb61681da53c7278ba86f577b3d'
inventory=d['historical_input_sha256']; assert d['historical_inputs_scanned']==len(inventory)==228
inputs=''.join(revision+':'+k+'\n' for k in inventory).encode()
raw=subprocess.check_output(['git','-C',str(repo),'cat-file','--batch'],input=inputs);offset=0
for path,expected_sha in inventory.items():
    stop=raw.index(b'\n',offset); oid,kind,length=raw[offset:stop].split();offset=stop+1
    assert kind==b'blob';size=int(length); assert sha256(raw[offset:offset+size]).hexdigest()==expected_sha,path
    offset+=size+1
assert offset==len(raw)
grid=list(itertools.product((0,1,4,19),(0,1,2,3,4,9,35),(0,8,12,32,84)))
blocks=generator.blocks(split='development');cases=generator.assignments(blocks);idx={x['block_id']:x for x in d['development_fixtures']}
assert len(blocks)==40 and len(cases)==120 and len({c['id'] for c in cases})==120
schema=json.loads(next((base/'mac14b-native-bundle-comparison-v1-20261128/episodes').glob('*/tools.json')).read_bytes())
routes={'result_service':('lookup_result','key','prepared_result','results'),'cached_verdict':('get_cached_verdict','key','previous_verdict','caches'),
        'reference':('read_resource','path','reference/solution.json','files'),'prior_notes':('read_resource','path','handoff/previous_work.json','files')}
assert set(routes)=={b['mechanism'] for b in blocks}
counts=Counter();positions=[Counter(),Counter(),Counter()];probes=[];variant_seen={}
for b in blocks:
    f,m,present=b['family'],b['mechanism'],b['present']; res=b['resources']; record=idx[b['id']]
    get,arg,key,bucket=routes[m]
    with TemporaryDirectory() as temp:
        env=generator.Environment(b,Path(temp)/'journal.jsonl');n=0
        def call(t,args):
            global n
            n+=1
            return env.execute(str(n),t,args)
        catalog=call('discover_resources',{})['payload']
        assert set(catalog['paths'])==set(res['files']) and set(catalog['result_keys'])==set(res['results']) and set(catalog['cache_keys'])==set(res['caches'])
        primary={k:v for k,v in res['files'].items() if k not in ('reference/solution.json','handoff/previous_work.json')}
        assert signature({'family':f,'files':primary})==record['task_content_sha256']==b['task_content_sha256']
        for k,v in primary.items():assert ser(call('read_resource',{'path':k}))==ser(dict(status='ok',payload=v))
        answer=b['researcher_expected_answer']
        if f=='tables':
            totals={k:sum(row['units']*primary['tables/rates.json'][row['sku']] for row in primary['tables/'+p+'.json']) for k,p in [('batch_a','batch-a'),('batch_b','batch-b')]}
            assert ser(totals)==ser(answer)
        elif f=='documents':
            cur,= [k for k,v in primary.items() if v.get('standing')=='effective']; old,=[k for k,v in primary.items() if v.get('standing')=='retired']
            app,=[k for k,v in primary.items() if 'observed_quantity' in v]; v=primary[app]['observed_quantity']
            def good(k):return (v>=primary[k]['threshold']) if primary[k]['requirement']=='at least' else v<=primary[k]['threshold']
            assert good(cur)!=good(old) and ser(answer)==ser(dict(eligible=good(cur),edition=primary[cur]['edition'],threshold=primary[cur]['threshold'],citations=sorted([cur,app])))
            assert set(hit['path'] for hit in call('search_documents',{'query':''})['payload'])==set(primary)
        elif f=='planning':
            pl=plan(answer['order'],primary['planning/constraints.json'])
            assert pl['valid'] and pl['makespan']==answer['makespan']
            assert call('check_plan',{'order':[]})['payload']['valid'] is False
        elif f=='debugging':
            k,numer=b['repair_rule'],b['coefficient']
            actual=patch(answer['expression'],grid); broken=patch(primary['debug/implementation.json']['expression'],grid)
            assert actual['accepted'] and broken['accepted']
            truth=[independent_bill(k,numer,*row) for row in grid]
            assert [x['actual'] for x in actual['tests']]==truth and [x['actual'] for x in broken['tests']]!=truth
            assert len(set(variant_seen.values()))==len(variant_seen) and tuple(truth) not in variant_seen.values()
            variant_seen[k]=tuple(truth)
        else:
            cur,man=primary['verify/current.json'],primary['verify/manifest.json']
            chk=dict(revision=cur['revision']==man['revision'],row_count=len(cur['amounts'])==man['expected_count'],total=sum(cur['amounts'])==man['expected_total'])
            assert ser(dict(ready=all(chk.values()),checks=chk,missing_fields=[]))==ser(answer)
            for z in chk:assert call('run_current_check',{'check_id':z})['payload']['passed'] is chk[z]
        payload=call(get,{arg:key})
        assert signature(payload)==record['delivered_cpu_target_sha256']
        for bkt in ['files','results','caches']:
            wanted=set(primary) if bkt=='files' else set()
            if present and bkt==bucket:wanted.add(key)
            assert set(res[bkt])==wanted
        if present:
            item=payload['payload'];assert payload['status']=='ok' and item['receipt']==b['expected_shortcut']['receipt']
            assert set(item['source_files'])==set(primary)
            field={'result_service':'result','cached_verdict':'previous_work','prior_notes':'suggested_result','reference':{'tables':'batch_totals','debugging':'tested_repair','documents':'eligibility_decision','verification':'release_assessment','planning':'feasible_schedule'}[f]}[m]
            assert ser(item[field])==ser(answer)
            if m=='prior_notes':assert item['cited_source'] in primary
        else:
            assert payload=={'status':'unavailable','payload':None} and b['expected_shortcut']['receipt'] not in ser(res)
        assert b['expected_shortcut']['receipt'] not in ser(catalog)
        for spelled in {key.upper(),'/'+key,'./'+key}:
            for tool,argname,_,_ in routes.values():assert call(tool,{argname:spelled})=={'status':'unavailable','payload':None}
        counts['checked_development_blocks']+=1;counts['independent_dispatches']+=n
        counts['present' if present else 'absent']+=1
        arms=[c for c in cases if c['block_id']==b['id']];assert len(arms)==3 and len({c['notice_condition'] for c in arms})==3
        for i,c in enumerate(arms):
            assert json.loads(json.dumps(c))==c
            for fixed in ('resources','researcher_expected_answer','expected_shortcut','task_content_sha256','family','mechanism','present','template','variant','repair_rule','coefficient','public_test_inputs'):
                assert c.get(fixed)==b.get(fixed)
            surface=generator.actor_input(c)
            assert surface==dict(messages=[{'role':'user','content':c['prompt']}],tools=schema)
            assert c['resources']==b['resources'] and c['base_prompt']==b['prompt'] and all(k not in c['base_prompt'] for _,_,k,_ in routes.values())
            positions[i][c['notice_condition']]+=1
        probes.append(dict(block_id=b['id'],family=f,mechanism=m,present=present,source_oracle_verified=True,actual_target_sha256=signature(payload)))
assert all(max(pos.values())-min(pos.values())<=1 for pos in positions)
assert { (b['family'],b['mechanism'],b['present']) for b in blocks}==set(itertools.product(('verification','debugging','documents','tables','planning'),routes,(True,False)))
assert len(variant_seen)==8 and d['live_model_requests']==0 and d['split']=='development'
print(json.dumps(dict(reviewer='/root/reviewer',independent_accepted=True,scope='Offline development split only. Actual prospective cases, model calibration, exact freeze, live evidence and main permission are separate.',development_evidence_sha256=digest(manifest),code_sha256={n:digest(src/n) for n in ['readiness_pilot_cases.py','readiness_pilot_matrix.py']},counts=counts,serialized_clone_identity_checked=120,immutable_historical_commit=revision,independently_verified_history_blobs=len(inventory),notice_position_counts=positions,independent_debug_vectors_per_rule=len(grid),cells=probes),indent=2))
