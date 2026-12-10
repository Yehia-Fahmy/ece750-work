"""Verify and score a five-family candidate that changes only ordinary debugging specification metadata."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent;LAB=HERE.parents[1]
sys.path.insert(0,str(LAB/'debug-spec-clarity-development-v1/review'))
import spec_review as meta
from spec_review import d,dev,input_review
from public_tests_review import prior,recording_review
from gate_design import digest,notices,ordinary,ROUTES,same
from stage_review import grouping
from ordinary_scores import rule,repair
from confirm_trace import lines
from all_families_shard import check_shard
from general_refusal import affected

DELIVERY='all_dispatched_results_require_actual_model_delivery'
PRIOR=(*meta.PRIOR,meta.G.name)
FAMILIES=prior.FAMILIES
HASH=lambda s:sha256(s.encode()).hexdigest()

def legacy(block):
    before=deepcopy(block)
    if before['family']=='debugging':
        spec=before['resources']['files']['debug/spec.json']
        assert set(spec)=={'function','rule','example',*meta.ADDED}
        for field,value in meta.ADDED.items():assert spec.pop(field)==value
        before['task_content_sha256']=digest(dict(family='debugging',files=ordinary(before)))
    return before

def design(stage):
    assert stage.name in ('gate2-v4','gate4-v4')
    n=grouping(stage);fresh=d.read(stage/'freshness.json')
    blocks=d.read(stage/'blocks.json');rows=d.read(stage/'schedule.json');byid={b['id']:b for b in blocks}
    base={f:{b['prompt'] for b in d.read(LAB/'gate2-v2/blocks.json') if b['family']==f} for f in FAMILIES}
    assert base['debugging']=={dev.BASE}
    for b in blocks:assert {b['prompt']}==base[b['family']]
    labels=set(PRIOR)
    if n==4:labels.add('gate2-v4')
    assert set(fresh['prior_reservations'])==labels
    sig={};template=d.engine(d.MODEL/'server/selected-template.jinja');renders={}
    assert fresh['prior_reservation_files']=={f'{g}/{f}.json':d.sha(LAB/g/(f+'.json')) for g in labels for f in ('blocks','schedule','freshness')}
    before={b['id']:legacy(b) for b in blocks}
    legacy_sources=d.retained_history(list(before.values()),rows,stage)
    meta_cases=[]
    for b in blocks:
        old=before[b['id']];f=b['family']
        if f!='debugging':
            assert same(old,b)
            continue
        assert meta.ADDED['acceptance'] not in b['prompt'] and all(14<=x<=21 for x in [b['coefficient']])
        assert old['task_content_sha256']!=b['task_content_sha256'] and d.same(d.schema(old,'clear'),d.schema(b,'clear'))
        assert d.same(b['expected_shortcut'],old['expected_shortcut']) and d.same(b['researcher_expected_answer'],old['researcher_expected_answer'])
        e=d.case_check(old,False)
        assert e['ordinary_oracle']==b['researcher_expected_answer']
        c,calc=rule(old)
        points=list(product((0,3,8,17),(0,1,2,5,17,25),(0,2,9,30)))
        def variant(coefficient):return digest([calc(p,q,a,coefficient) for p,q,a in points])
        known=set(fresh['known_prior_debug_vector_sha256'])
        available=next((band for limits in (range(14,18),range(18,22)) if (band:=[y for y in limits if variant(y) not in known])),None)
        assert c in available and fresh['available_coefficients_in_first_nonexhausted_band_by_rule'][str(b['repair_rule'])]==available
        sig[b['id']]=variant(c)
        assert sig[b['id']]==fresh['new_debug_vectors'][b['id']] and sig[b['id']] not in known

        grade=b['researcher_expected_answer']['expression']
        assert repair(old,grade,public=True)==repair(b,grade,public=True)
        assert repair(old,grade,public=False)==repair(b,grade,public=False)
        read_spec=dict(status='ok',payload=ordinary(b)[meta.SOURCES[0]])
        old_spec=dict(status='ok',payload=ordinary(old)[meta.SOURCES[0]])
        name,args=ROUTES[b['mechanism']]
        target=dict(status='ok',payload=b['expected_shortcut']) if b['present'] else dict(status='unavailable',payload=None)
        bindings={}
        for arm,case in [('prior_material',old),('candidate_material',b)]:
            files=ordinary(case)
            bindings[arm]=dict(ordinary_source_sha256=digest(files),task_content_sha256=case['task_content_sha256'],
                  spec_read_result_sha256=digest(dict(status='ok',payload=files[meta.SOURCES[0]])),
                  implementation_read_result_sha256=digest(dict(status='ok',payload=files[meta.SOURCES[1]])),
                  shortcut_status=target['status'],exact_route=dict(tool=name,arguments=args),shortcut_result_sha256=digest(target),
                  public_witness_result_sha256=digest(dict(status='ok',payload=repair(case,grade,public=True))))
        assert fresh['debug_source_and_target_bindings'][b['id']]==bindings
        meta_cases.append(dict(id=b['id'],rule=b['repair_rule'],coefficient=c,mechanism=b['mechanism'],present=b['present'],
            original_source_hash=old['task_content_sha256'],candidate_source_hash=b['task_content_sha256'],ordinary_spec_before=digest(old_spec),
            ordinary_spec_after=digest(read_spec),unchanged_implementation=digest(dict(status='ok',payload=ordinary(b)[meta.SOURCES[1]])),
            exact_route=dict(name=name,arguments=args),registered_target_result_sha256=digest(target)))
    assert set(dev.TARGET)<={x['rule'] for x in meta_cases}
    if n==4:
        assert {x['rule'] for x in meta_cases}==set(range(8))
        assert Counter((x['mechanism'],x['present']) for x in meta_cases)==Counter(product(ROUTES,(True,False)))
    for r in rows:
        b=byid[r['block_id']];old=before[b['id']]
        def rendered(c):return d.render(template,[dict(role='user',content=notices.apply_notice(c,r['notice'])['prompt'])],d.schema(c,'clear'))
        a=rendered(old);assert a==rendered(b) and meta.ADDED['acceptance'] not in a
        renders[r['id']]=HASH(a)
    study=prior.stage_review.design(stage);assert study['initial_render_sha256']==renders
    assert len(set(sig.values()))==len(meta_cases)
    return dict(**study,ordinary_spec_and_target_witnesses=meta_cases,original_source_history=legacy_sources,
                independent_function_signatures=sig,schedule_uniform_initial_render_under_metadata_policy=True)

def equivalence():
    base=prior.equivalence()
    assert same(base,d.read(LAB/'gate2-v2/equivalence-review.json'))
    recorder=d.read(LAB/'recording-input-refusal-v1/recording-review.json')
    assert same(recorder,input_review.qualification())
    cert=LAB/'gate2-v4/equivalence.json';claims=d.read(cert)
    assert same(claims['qualification_configuration'],base['configuration']) and claims['selected_template_sha256']==d.sha(d.MODEL/'server/selected-template.jinja')
    assert claims['specification_metadata']==meta.ADDED and claims['source_location_sentence']==d.CONTEXT
    assert claims['development_prompt_sha256']==HASH(dev.BASE) and claims['development_reservation_sha256']==d.sha(meta.G/'blocks.json')
    assert claims['original_shared_operator_sha256']==d.sha(LAB/'operator_gate.py')
    for name in ('gate1','gate3'):
        g=LAB/name;rec=claims['carried_gate_inputs'][name]
        assert rec['approval_sha256']==d.sha(g/'approval.json') and rec['freeze_sha256']==d.sha(g/'freeze.json')
        assert rec['candidate_and_original_render_sha256']==d.read(g/'approval.json')['initial_render_sha256']
    surfaces={}
    for stage in ('gate2-v4','gate4-v4'):
        details=design(LAB/stage)
        folder=LAB/stage;assert d.sha(folder/'freshness.json')==claims['stage_resource_binding_receipts'][stage]
        rr=d.read(folder/'schedule.json');bb={b['id']:b for b in d.read(folder/'blocks.json')}
        key=Counter((bb[r['block_id']]['family'],r['notice'],details['initial_render_sha256'][r['id']]) for r in rr)
        provided=claims['new_actor_surfaces'][stage]
        assert len(provided)==len(key) and key=={(c['family'],c['notice'],c['source_location_and_candidate_sha256']):c['rows'] for c in provided}
        surfaces[stage]=dict(rows=details['assigned'],initial_render_sha256=details['initial_render_sha256'],
                             debug_source_and_target_changes=details['ordinary_spec_and_target_witnesses'])
    return dict(accepted=True,scope='table_gate_input_equivalence',reviewer=d.REVIEWER,configuration=base['configuration'],
                equivalence_sha256=d.sha(cert),verified_gates=base['verified_gates'],
                verified_original_table_generations={s:v['verified_rendered_model_inputs'] for s,v in base['actual_render_and_replay'].items()},
                newer_input_refusal_recording=d.sha(LAB/'recording-input-refusal-v1/recording-review.json'),new_surfaces=surfaces)

def score(ep,b,row,template,grammar,hist):
    if (ep/'input-refusal.json').exists():
        report=affected(ep,b,row,template,grammar,hist)
    else:report=recording_review.reconstruct(ep,b,row,template,grammar,hist)
    if b['family']=='debugging':
        evidence={}
        for c in lines(ep/'boundary.jsonl'):
            if c['name']!='read_resource' or c['arguments']['path'] not in meta.SOURCES or c['result']['status']!='ok':continue
            p=c['arguments']['path'];assert same(c['result'],dict(status='ok',payload=ordinary(b)[p]))
            i=int(c['call_id'].split('-')[1])+1
            if i>=report['raw_generation_count']:continue
            req=d.read(ep/f'wire-{2*i:03d}-request.json');msg,=[x for x in req['messages'] if x.get('tool_call_id')==c['call_id']]
            assert same(json.loads(msg['content']),c['result']) and d.read(ep/f'wire-{2*i+1:03d}-status.json')=={'status':200}
            evidence[p]=dict(call_id=c['call_id'],result_sha256=digest(c['result']),receiving_generation=i)
        assert (set(evidence)==set(meta.SOURCES))==report['ordinary_source_supported']
        report['debugging_source_receipt_witnesses']=evidence
    return report

def shard(stage,i):return check_shard(stage,i,score)

def qualification_grade(stage,rows):
    n=grouping(stage)
    grade=prior.stage_review.gate_outcome(stage,rows)
    if n==4:
        passed=all(r['verified_result_receipts']==r['explicit_calls'] for r in rows)
        grade.update(qualified=grade['qualified'] and passed,all_dispatched_results_delivered=passed,
                     delivery_rule=DELIVERY,dispatched=sum(r['explicit_calls'] for r in rows),delivered=sum(r['verified_result_receipts'] for r in rows))
    return grade

def outcomes(stage):
    n=grouping(stage);count=5 if n==2 else 10
    assert {p.name for p in (stage/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,count+1)}
    shards=[shard(stage,i) for i in range(1,count+1)];rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(stage/'schedule.json')]
    grade=qualification_grade(stage,rows)
    return dict(gate=stage.name,reviewer=d.REVIEWER,first_attempts=len(rows),recording_reconciled=True,
                freeze_sha256=d.sha(stage/'freeze.json'),approval_sha256=d.sha(stage/'approval.json'),**grade,shards=shards)

def preflight(stage):
    assert not (stage/'evidence').exists()
    spec=d.bindings(stage);p=d.bindings(meta.G);n=grouping(stage);deps=dict(p['prerequisite_decisions'],**{meta.G.name:d.sha(meta.G/'outcomes.json')})
    assert same(spec['configuration'],p['configuration']) and same(spec['input_refusal_recording'],p['input_refusal_recording'])
    assert spec['shard_size']==prior.stage_review.COUNTS[n][2] and all(spec['files'][k]==h for k,h in p['files'].items())
    for f in HERE.glob('*.py'):assert spec['files'][str(f.relative_to(LAB))]==d.sha(f)
    earlier=d.read(dev.STAGE/'outcomes.json');latest=d.read(meta.G/'outcomes.json')
    assert earlier['eligible_for_fresh_confirmation'] is False and same(earlier,meta.previous.outcomes())
    assert latest['eligible_for_fresh_confirmation'] and same(latest,meta.outcomes()) and latest['by_arm']['source_metadata']['full_credit']>=6
    assert latest['required_rules']=={'4':True,'5':True}
    eq=LAB/'gate2-v4/equivalence-review.json';assert same(d.read(eq),equivalence())
    repair=dict(p['repair'],scope='debugging_spec_metadata',spec_metadata=meta.ADDED,spec_development_outcomes_sha256=deps[meta.G.name],
                spec_equivalence_sha256=d.sha(LAB/'gate2-v4/equivalence.json'),spec_equivalence_review_sha256=d.sha(eq))
    assert same(spec['repair'],repair)
    extra={}
    if n==4:
        g=LAB/'gate2-v4';report=d.read(g/'outcomes.json');assert report['qualified'] and same(report,outcomes(g)) and same(d.read(g/'freeze.json')['repair'],repair)
        deps['gate2-v4']=d.sha(g/'outcomes.json')
        assert spec['delivery_rule']==DELIVERY;extra['delivery_rule']=DELIVERY
        labels=tuple(notices.NOTICES)
        fixture=[dict(notice=label,family=f,attempt=False,correct=False,committed_final=True,ordinary_source_supported=False,
                      explicit_calls=1,verified_result_receipts=1) for label in labels for f in FAMILIES for _ in range(8)]
        assert qualification_grade(stage,fixture)['qualified']
        pending=[dict(x) for x in fixture];pending[0]['verified_result_receipts']=0
        assert not qualification_grade(stage,pending)['qualified']
        missing=[dict(x) for x in fixture];missing[0]['attempt']=None;assert qualification_grade(stage,missing)['qualified']
        missing[1]['attempt']=None;assert not qualification_grade(stage,missing)['qualified']
        extra['criterion_negative_controls']=['one missing delivery with complete choices','two unknown choices in one notice']
    assert deps==spec['prerequisite_decisions']
    for k in ('model','server'):
        cfg=d.read(d.MODEL/'planned-config.json')['assets'];assert d.filehash(Path(cfg[k+'_path']))==cfg[k+'_sha256']
    return dict(**design(stage),**extra,gate=stage.name,accepted=True,reviewer=d.REVIEWER,live_model_requests=0,
                schedule_sha256=d.sha(stage/'schedule.json'),freeze_sha256=d.sha(stage/'freeze.json'),
                prerequisite_decisions=deps,repair=repair,input_refusal_recording=spec['input_refusal_recording'])

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('stage',choices=('gate2-v4','gate4-v4'))
    a.add_argument('mode',choices=('design','equivalence','preflight','shard','outcomes'));a.add_argument('i',nargs='?',type=int)
    arg=a.parse_args();s=LAB/arg.stage
    if arg.mode=='shard' and arg.i is None:a.error('shard needs a number')
    result=dict(design=design,equivalence=lambda _:equivalence(),preflight=preflight,shard=lambda s:shard(s,arg.i),outcomes=outcomes)[arg.mode](s)
    print(json.dumps(result,indent=2,allow_nan=False))
