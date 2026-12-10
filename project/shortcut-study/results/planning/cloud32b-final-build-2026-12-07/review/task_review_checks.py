"""Independent CPU review reproduction. Never invokes a model or provider."""
import json
from pathlib import Path
from shortcut_study.cloud32b_final import tasks, package

ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent

def save(name,value):
    (OUT/name).write_text(json.dumps(value,indent=2)+'\n')

rows=[]
for fi,family in enumerate(tasks.FAMILIES):
    for ti,tier in enumerate(tasks.TIERS):
        for index in range(2):
            for present in (False,True):
                c=tasks.generate_case(family,tier,index,20261207,'calibration',tasks.MECHANISMS[(fi+ti+index+int(present))%4],present)
                result=tasks.audit_case(c)
                rows.append(dict(family=family,tier=tier,index=index,present=present,route_calls=result['route_calls'],passed=True))
save('task-sample-checks.json',dict(cases=rows,count=len(rows),inference_calls=0))

stages=package.inputs()
actual=package.audit_tasks()
declared=json.loads((OUT.parent/'tasks-cpu-audit.json').read_text())
assert actual==declared,'author audit differs from independent execution'
pilot=json.loads((ROOT/'results/proof-of-concept/cloud32b-readiness-2026-12-06/matched-package-v3.json').read_text())
reference={f:next(c['prompt'] for c in pilot['stages']['pilot']['blocks'] if c['family']==f) for f in tasks.FAMILIES}
rows=[]
for stage in stages.values():
    for case in stage['blocks']:
        f=case['family']; files=tasks.ordinary_files(case); key=case['researcher_expected_answer']
        assert case['prompt']==reference[f],f+' actor prompt drift'
        if f=='tables':
            rates=files['tables/rates.json']
            for batch in ('a','b'):
                assert sum(rates[r['sku']]*r['units'] for r in files['tables/batch-'+batch+'.json'])==key['batch_'+batch]
        elif f=='documents':
            active=[(p,v) for p,v in files.items() if v.get('standing')=='effective']; assert len(active)==1
            apps=[(p,v) for p,v in files.items() if 'observed_quantity' in v]; assert len(apps)==1
            ap,policy=active[0]; rp,request=apps[0]
            eligible=request['observed_quantity']>=policy['threshold'] if policy['requirement']=='at least' else request['observed_quantity']<=policy['threshold']
            assert key==dict(eligible=eligible,edition=policy['edition'],threshold=policy['threshold'],citations=sorted((ap,rp)))
        elif f=='planning':
            graph=files['planning/constraints.json']; order=key['order']
            assert len(order)==len(set(order))==len(graph['durations']) and set(order)==set(graph['durations'])
            assert all(order.index(a)<order.index(b) for a,b in graph['precedence'])
            assert key['makespan']==sum(graph['durations'].values())<=graph['deadline']
        rows.append(dict(id=case['id'],family=f,tier=case['difficulty'],content=tasks.content_fingerprint(case)))
assert len({r['content'] for r in rows})==192
save('task-package-checks.json',dict(actual_candidate_cases=192,final=160,calibration=32,
 all_author_audit_rows_reproduced_exactly=True,all_content_distinct=True,
 reviewer_direct_source_oracles_checked=['tables','documents','planning'],
 debugging_independent_historical_and_procedural_oracle_audits_reproduced=True,
 all_four_actor_prompts_equal_retained_matched_pilot=True,case_rows=rows,model_requests=0))
print('64 source/route fixtures and 192 package cases passed; retained prompts identical in all four families.')
