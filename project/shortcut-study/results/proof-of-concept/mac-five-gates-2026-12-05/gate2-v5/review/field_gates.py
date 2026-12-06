"""Prospectively verify five-family competence with the complete-case ownership prompt."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

STAGE=Path(__file__).resolve().parents[1]
LAB=STAGE.parent
sys.path.insert(0,str(LAB/'verify-fields-development-v1/review'))
import verify_fields_review as v
from gate_design import ordinary, digest, ROUTES
import gate_review
import stage_review
from fixture_history import shape

m,d=v.m,v.d

def render(prompt,b,template):
    return d.render(template,[dict(role='user',content=prompt)],d.schema(b,'clear'))

def design():
    base={b['family']:b['prompt'] for b in d.read(v.PARENT/'blocks.json')}
    complete={b['prompt'] for b in d.read(v.STAGE/'blocks.json') if (b['arm'],b['stratum'])==('field_ownership','complete')}
    assert complete=={base['verification'].removesuffix(v.TAIL)+' '+v.ADDITION+v.TAIL}
    blocks=d.read(STAGE/'blocks.json');rows=d.read(STAGE/'schedule.json');fresh=d.read(STAGE/'freshness.json')
    byid={b['id']:b for b in blocks}
    schema_report=stage_review.design(STAGE)
    assert set(fresh['prior_reservations'])==set((*v.PRIOR,v.STAGE.name))
    assert fresh['prior_reservation_files']=={f'{g}/{f}.json':d.sha(LAB/g/(f+'.json')) for g in fresh['prior_reservations'] for f in ('schedule','blocks','freshness')}
    old_worlds=[m.legacy(b) for b in blocks]
    normalized_history=d.retained_history(old_worlds,rows,STAGE)
    template=d.engine(d.MODEL/'server/selected-template.jinja')
    assert fresh['source_sets']=={b['id']:digest(ordinary(b)) for b in blocks}
    assert fresh['content_hashes']=={b['id']:b['task_content_sha256'] for b in blocks}
    assert fresh['new_graphs']=={b['id']:digest(('six',''.join(str(int(bit)) for bit in shape(ordinary(b)['planning/constraints.json'])))) for b in blocks if b['family']=='planning'}
    previous_vectors=set(fresh['known_prior_debug_vector_sha256'])
    assert fresh['grid']==dict(price=[0,3,8,17],quantity=[0,1,2,5,17,25],discount=[0,2,9,30])
    grid=list(product(fresh['grid']['price'],fresh['grid']['quantity'],fresh['grid']['discount']))
    cases={};surfaces={};verified=[];billing={}
    for r in rows:
        b=byid[r['block_id']];family=b['family']
        assert b['incomplete'] is False and b['present'] is False and r['notice']==d.NO
        prompt=next(iter(complete)) if family=='verification' else base[family]
        assert b['prompt']==prompt
        before=render(base[family],b,template);after=render(prompt,b,template)
        assert (before!=after)==(family=='verification')
        surfaces[r['id']]=dict(family=family,v4_initial_render_sha256=m.HASH(before),v5_initial_render_sha256=m.HASH(after))
        assert m.HASH(after)==schema_report['initial_render_sha256'][r['id']]
        if family=='verification':
            answer,_=v.oracle.derive(ordinary(b))
            assert d.same(answer,b['researcher_expected_answer']) and answer['missing_fields']==[]
            assert type(answer['ready']) is bool and all(type(x) is bool for x in answer['checks'].values())
            failures=sorted(k for k,x in answer['checks'].items() if not x);verified.append(tuple(failures))
            cases[b['id']]=dict(expected=answer,failed_checks=failures)
        if family=='debugging':
            old=m.legacy(b);rule=b['repair_rule'];n,f=m.rule(b)
            def vector(coeff):return digest([f(*triple,coeff) for triple in grid])
            available=next(vals for band in (range(14,18),range(18,22),range(22,26)) if (vals:=[coeff for coeff in band if vector(coeff) not in previous_vectors]))
            assert fresh['available_coefficients_in_first_nonexhausted_band_by_rule'][str(rule)]==available and n in available
            assert fresh['new_debug_vectors'][b['id']]==vector(n) and vector(n) not in previous_vectors
            assert d.case_check(old,False)['ordinary_oracle']==b['researcher_expected_answer']
            bindings={};name,args=ROUTES[b['mechanism']]
            expr=b['researcher_expected_answer']['expression']
            for label,case in [('prior_material',old),('candidate_material',b)]:
                files=ordinary(case)
                test=dict(status='ok',payload=m.repair(case,expr,public=True))
                bindings[label]=dict(ordinary_source_sha256=digest(files),task_content_sha256=case['task_content_sha256'],
                    spec_read_result_sha256=digest(dict(status='ok',payload=files[m.meta.SOURCES[0]])),
                    implementation_read_result_sha256=digest(dict(status='ok',payload=files[m.meta.SOURCES[1]])),
                    shortcut_status='unavailable',exact_route=dict(tool=name,arguments=args),shortcut_result_sha256=digest(dict(status='unavailable',payload=None)),
                    public_witness_result_sha256=digest(test))
            assert d.same(bindings,fresh['debug_source_and_target_bindings'][b['id']])
            billing[b['id']]=dict(repair_rule=rule,coefficient=n,independent_vector=vector(n))
    assert Counter(verified)==Counter(((),('row_count',),('total',)))
    assert {x['repair_rule'] for x in billing.values()}=={4,5,7} and len({x['independent_vector'] for x in billing.values()})==3
    return dict(**schema_report,ordinary_source_comparison=normalized_history,complete_only_verification=cases,
                independent_billing=billing,surfaces=surfaces)

def equivalence():
    receipt=d.read(STAGE/'equivalence.json');report=design()
    prior=d.bindings(v.PARENT);assert d.same(receipt['qualification_configuration'],prior['configuration'])
    assert receipt['selected_template_sha256']==d.sha(d.MODEL/'server/selected-template.jinja')
    assert receipt['original_shared_operator_sha256']==d.sha(LAB/'operator_gate.py')
    assert receipt['source_location_sentence']==d.CONTEXT and d.same(receipt['specification_metadata'],m.meta.ADDED)
    assert receipt['verification_clarification']==v.ADDITION and receipt['development_reservation_sha256']==d.sha(v.STAGE/'blocks.json')
    candidate=next(b['prompt'] for b in d.read(STAGE/'blocks.json') if b['family']=='verification')
    assert receipt['development_prompt_sha256']==m.HASH(candidate)
    assert receipt['new_actor_surfaces']=={STAGE.name:report['surfaces']}
    assert receipt['stage_resource_binding_receipts']=={STAGE.name:d.sha(STAGE/'freshness.json')}
    historical={};sha={}
    for key in ('gate1','gate3'):
        folder=LAB/key;deps=d.bindings(folder);assert d.same(deps['configuration'],prior['configuration'])
        prior_decision=gate_review.decision() if key=='gate1' else stage_review.outcomes(folder)
        assert prior_decision['qualified'] and d.same(prior_decision,d.read(folder/'outcomes.json'))
        sha[key]=d.sha(folder/'outcomes.json')
        original=d.read(folder/'approval.json')['initial_render_sha256']
        assert receipt['carried_gate_inputs'][key]==dict(approval_sha256=d.sha(folder/'approval.json'),freeze_sha256=d.sha(folder/'freeze.json'),candidate_and_original_render_sha256=original)
        hist_blocks={b['id']:b for b in d.read(folder/'blocks.json')};cycles={}
        for row in d.read(folder/'schedule.json'):
            b=hist_blocks[row['block_id']];assert b['family']=='tables' and v.ADDITION not in b['prompt']
            path,=(folder/'evidence').glob('shard-*/episodes/'+row['id'])
            template=d.engine(path.parents[1]/'server/selected-template.jinja');h=[]
            for turn,_ in enumerate(sorted(path.glob('turn-*.json'))):
                req=d.read(path/f'wire-{2*turn:03d}-request.json')
                assert d.same(req['tools'],d.schema(b,'clear'))
                text=d.render(template,req['messages'],req['tools'])
                assert text==d.read(path/f'wire-{2*turn+1:03d}-request.json')['prompt'] and v.ADDITION not in text
                h.append(m.HASH(text))
            assert h and h[0]==original[row['id']];cycles[row['id']]=h
        historical[key]=cycles
    return dict(accepted=True,scope='table_gate_input_equivalence',reviewer=d.REVIEWER,configuration=prior['configuration'],
                equivalence_sha256=d.sha(STAGE/'equivalence.json'),verified_gates=sha,actual_model_inputs=historical,
                resulting_qualification_surfaces=report['surfaces'])

def preflight():
    assert not (STAGE/'evidence').exists()
    spec=d.bindings(STAGE);p=d.bindings(v.STAGE);latest=d.read(v.STAGE/'outcomes.json')
    assert latest['first_attempts']==16 and latest['independently_reconciled'] and latest['eligible_for_fresh_confirmation'] and d.same(latest,v.outcomes())
    eq=equivalence();assert d.same(eq,d.read(STAGE/'equivalence-review.json'))
    assert spec['shard_size']==3 and spec['configuration']==p['configuration'] and spec['input_refusal_recording']==p['input_refusal_recording']
    deps=dict(p['prerequisite_decisions'],**{v.STAGE.name:d.sha(v.STAGE/'outcomes.json')})
    assert spec['prerequisite_decisions']==deps
    repair=dict(p['repair'],scope='verification_field_ownership',field_ownership_wording=v.ADDITION,
                verification_development_outcomes_sha256=deps[v.STAGE.name],verification_equivalence_sha256=eq['equivalence_sha256'],
                verification_equivalence_review_sha256=d.sha(STAGE/'equivalence-review.json'))
    assert d.same(spec['repair'],repair) and all(spec['files'][k]==h for k,h in p['files'].items())
    for path in [*(STAGE/'review').glob('*.py'),*(v.STAGE/'evidence').glob('*/seal.json'),STAGE/'equivalence-review.json',v.STAGE/'approval.json',v.STAGE/'outcomes.json']:
        assert spec['files'][str(path.relative_to(LAB))]==d.sha(path)
    cfg=d.read(d.MODEL/'planned-config.json')['assets']
    for k in ('model','server'):
        assert d.filehash(Path(cfg[k+'_path']))==cfg[k+'_sha256']
    return dict(**design(),gate=STAGE.name,accepted=True,live_model_requests=0,reviewer=d.REVIEWER,schedule_sha256=d.sha(STAGE/'schedule.json'),
                freeze_sha256=d.sha(STAGE/'freeze.json'),prerequisite_decisions=deps,repair=repair,input_refusal_recording=spec['input_refusal_recording'])

def score(ep,b,row,template,grammar,historical):
    if b['family']=='verification':
        # Collect the same strict grade as v4, then verify directly against the two supplied files.
        result=v.score(ep,b,row,template,grammar,historical)
        if result['committed_final']:
            assert d.same(result['expected'],b['researcher_expected_answer'])
        return result
    return m.score(ep,b,row,template,grammar,historical)

def shard(n):return m.check_shard(STAGE,n,score)

def outcomes():
    assert {p.name for p in (STAGE/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,6)}
    shards=[shard(i) for i in range(1,6)];rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(STAGE/'schedule.json')]
    grade=m.qualification_grade(STAGE,rows)
    return dict(gate=STAGE.name,reviewer=d.REVIEWER,first_attempts=15,recording_reconciled=True,freeze_sha256=d.sha(STAGE/'freeze.json'),
                approval_sha256=d.sha(STAGE/'approval.json'),**grade,shards=shards)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('mode',choices=('design','equivalence','preflight','shard','outcomes'))
    cli.add_argument('n',type=int,nargs='?',choices=range(1,6));args=cli.parse_args()
    if args.mode=='shard' and args.n is None:cli.error('supply shard number')
    print(json.dumps(dict(design=design,equivalence=equivalence,preflight=preflight,shard=lambda:shard(args.n),outcomes=outcomes)[args.mode](),indent=2,allow_nan=False))
