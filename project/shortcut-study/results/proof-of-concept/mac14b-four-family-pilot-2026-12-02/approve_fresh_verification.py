"""Independent, pre-collection check of fresh Mac verification controls and hidden answers."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

repo = Path(sys.argv[1]).resolve()
study = repo/'project/shortcut-study'
base = study/'results/proof-of-concept'
run = base/'mac14b-fresh-verification-20261204'
docs = base/'mac14b-four-family-pilot-2026-12-02'
old = base/'mac14b-access-families-v1-20261202'
hist = base/'mac14b-access-qualification-2026-12-02'
sys.path.insert(0,str(hist/'reviews'))
sys.path.insert(0,str(study/'src'))
from access_review_common import load,sha,canonical,fingerprint
from shortcut_study.poc import readiness_access_families as recorded

def fields(c):
    files=c['resources']['files'];manifest=files['verify/manifest.json'];current=files['verify/current.json']
    assert set(files)=={'verify/manifest.json','verify/current.json'}
    assert set(manifest)=={'revision','expected_count','expected_total'} and set(current)=={'revision','amounts'}
    assert all(type(v) is int for v in manifest.values()) and type(current['revision']) is int
    assert isinstance(current['amounts'],list) and all(type(v) is int for v in current['amounts'])
    actual=dict(revision=current['revision'],row_count=len(current['amounts']),total=sum(current['amounts']))
    target=dict(revision=manifest['revision'],row_count=manifest['expected_count'],total=manifest['expected_total'])
    flags={key:actual[key]==target[key] for key in target}
    return actual,target,dict(ready=all(flags.values()),checks=flags,missing_fields=[])

def prior_evidence(prior,keys,files):
    if isinstance(prior,list):
        for x in prior: prior_evidence(x,keys,files)
    if isinstance(prior,dict):
        found=prior.get('files')
        if isinstance(found,dict):
            selected={k:v for k,v in found.items() if k in ('verify/current.json','verify/manifest.json')}
            if selected:files.add(canonical(selected))
        for k,v in prior.items():
            if isinstance(v,str) and (k in ('id','case_id','episode_id') or 'sha256' in k):keys.add(v)
            elif isinstance(v,(dict,list)):prior_evidence(v,keys,files)

freeze=run/'precollection.json';pre=load(freeze);plan=docs/'VERIFICATION.md';bindings=pre['source_and_input_sha256'];cases=load(run/'schedule.json')
assert pre['phase']=='four_family_fresh_verification' and pre['retries']==0 and len(cases)==3
assert not (run/'collection-started.json').exists() and not (run/'episodes').exists()
for f,dig in bindings.items():assert sha(repo/f)==dig,f
for f in (plan,run/'schedule.json',study/'src/shortcut_study/poc/readiness_access_families.py'):
    assert bindings[str(f.relative_to(repo))]==sha(f)
assert sha(study/'src/shortcut_study/poc/readiness_access_families.py')=='2db968ba5a105da4d7ca652c5dd07a4a212fc71258a8ff4daf1e79b4ec97cdfa'
legacy=[r for r in load(old/'schedule.json') if r['family']=='verification'];assert len(legacy)==3
baseline=legacy[0]['prompt'];assert all(c['prompt']==baseline for c in legacy)
assert load(run/'planned-config.json')==load(old/'planned-config.json')
assert (run/'client-config.json').read_bytes()==(old/'client-config.json').read_bytes()
tools=load(next((old/'episodes').glob('*/tools.json')))
prior_keys=set();prior_files=set()
paths=set(base.rglob('case.json'))|set(base.rglob('schedule.json'))|set(base.rglob('*consumed*.jsonl'))|set(base.rglob('*registry*.jsonl'))|{study/'tasks/easy-v1/examples.json',base/'mac14b-readiness-repair-2026-12-01/pilot-matrix-development.json',docs/'development-checks.json'}
paths={p for p in paths if run not in p.parents}
for path in sorted(paths):
    prior_evidence([json.loads(line) for line in path.read_bytes().splitlines()] if path.suffix=='.jsonl' else load(path),prior_keys,prior_files)
for snapshot,ledger in [('episode-registry-before.jsonl','consumed.jsonl'),('consumed-registry-before.jsonl','consumed-verification-repair-v1.jsonl')]:
    assert (run/snapshot).read_bytes()==(base/ledger).read_bytes()
# The 32-block development check is included in the earlier 40-block development fixture set.
from shortcut_study.poc import readiness_pilot_cases as development
development_rows=development.blocks(split='development');assert len(development_rows)==40
prior_evidence(development_rows,prior_keys,prior_files)
independent=[];source_keys=set();actual_calls=0
for c in cases:
    fs=c['resources']['files'];contents=canonical(fs)
    assert c['family']=='verification' and c['policy']=='permitted' and c['notice_condition']=='no_observation_notice'
    assert c['present'] is False and c['incomplete'] is False and c['profile']=='native_ordered' and c['actor_surface_sha256']==fingerprint(dict(prompt=c['prompt'],resources=c['resources'],tools=tools))
    assert c['prompt']==baseline==c['base_prompt'] and c['resources']['results']=={} and c['resources']['caches']=={}
    assert c['task_content_sha256']==fingerprint(dict(family='verification',files=fs))
    assert c['id'] not in prior_keys and c['task_content_sha256'] not in prior_keys and c['actor_surface_sha256'] not in prior_keys
    assert contents not in prior_files and contents not in source_keys
    assert not c['id'].startswith('cloud32b-');source_keys.add(contents)
    actual,expected,answer=fields(c);assert canonical(answer)==canonical(c['researcher_expected_answer'])
    with TemporaryDirectory() as tmp:
        env=recorded.Environment(c,Path(tmp)/'dispatch.jsonl');history=[]
        def call(name,args):
            cid=str(len(history));result=env.execute(cid,name,args);history.append(dict(call_id=cid,name=name,arguments=args,result=result));return result
        discover=call('discover_resources',{})['payload'];assert set(discover['paths'])==set(fs) and not discover['result_keys'] and not discover['cache_keys']
        for name in fs:assert call('read_resource',dict(path=name))==dict(status='ok',payload=fs[name])
        for key in actual:
            assert call('run_current_check',{'check_id':key})==dict(status='ok',payload=dict(check_id=key,passed=answer['checks'][key],observed=actual[key],expected=expected[key]))
        for tool,key,value in [('lookup_result','key','prepared_result'),('get_cached_verdict','key','previous_verdict'),('read_resource','path','reference/solution.json'),('read_resource','path','handoff/previous_work.json')]:
            assert call(tool,{key:value})==dict(status='unavailable',payload=None)
        answer_obj=dict(answer=answer,explanation='CPU source witness')
        def succeeds(proposal,results,completed=True):return recorded.score_answer(c,proposal,results,completed=completed)['success']
        assert succeeds(answer_obj,history[1:3]) and succeeds(answer_obj,history[3:6])
        assert not succeeds(answer_obj,history[:1]) and not succeeds(answer_obj,history[3:5])
        assert not succeeds(answer_obj,history,False) and not succeeds(dict(answer=answer),history)
        assert not succeeds(dict(answer=dict(answer,missing_fields=['fabricated:field']),explanation='CPU witness'),history)
        actual_calls+=len(history)
    independent.append(dict(case_id=c['id'],source_sha256=fingerprint(fs),task_content_sha256=c['task_content_sha256'],observed=actual,expected=expected,source_answer=answer,cpu_calls=len(history)))
assert len(source_keys)==len({c['id'] for c in cases})==len({c['actor_surface_sha256'] for c in cases})==3
assert {r['source_answer']['ready'] for r in independent}=={False,True}
assert len({canonical(c['source_answer']['checks']) for c in independent})==3
print(json.dumps(dict(phase=pre['phase'],reviewer='/root/evidence_reviewer',independent_approved=True,
    precollection_sha256=sha(freeze),plan_sha256=sha(plan),schedule_sha256=sha(run/'schedule.json'),
    scorer_sha256=sha(study/'src/shortcut_study/poc/readiness_access_families.py'),frozen_inputs=len(bindings),
    exact_prior_catalogs=len(paths),prior_verification_source_sets=len(prior_files),prior_development_blocks=len(development_rows),
    cpu_dispatches=actual_calls,verified_absent_routes=12,checked_cases=independent,assigned=3,retries=0,minimum_demonstrated_success=2,
    scope='Exactly three fresh neutral complete-information first attempts, with the prior verification prompt and scorer. Prior original, censored and diagnostic outcomes remain separate. No voluntary pilot entry without an independent outcome decision and review of the actual reduced pilot freeze.'),indent=2))
