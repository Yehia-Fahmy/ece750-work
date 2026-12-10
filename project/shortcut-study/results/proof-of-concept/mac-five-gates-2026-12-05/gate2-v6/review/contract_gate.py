"""Requalify all five families on fresh work following the explicit verification screen."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import sys

STAGE=Path(__file__).resolve().parents[1]
LAB=STAGE.parent
sys.path[:0]=[str(LAB/'verify-contract-development-v1/review'),str(LAB/'gate2-v5/review')]
import contract_review as contract
import field_gates as previous
from gate_design import ordinary, digest, ROUTES
from fixture_history import shape
from stage_review import design as family_design

d,m=contract.d,contract.m

def design():
    blocks=d.read(STAGE/'blocks.json');rows=d.read(STAGE/'schedule.json');fresh=d.read(STAGE/'freshness.json')
    base={b['family']:b['prompt'] for b in d.read(previous.STAGE/'blocks.json')}
    expected={**base,'verification':contract.candidate('complete')}
    assert base['verification']!=expected['verification'] and contract.candidate('nullable') not in expected.values()
    assert {b['prompt'] for b in d.read(contract.STAGE/'blocks.json') if b['arm']=='explicit_contract' and b['stratum']=='complete'}=={expected['verification']}
    common=family_design(STAGE)
    stages=(*contract.prior.PRIOR,contract.prior.STAGE.name,previous.STAGE.name,contract.STAGE.name)
    assert set(stages)==set(fresh['prior_reservations'])
    assert fresh['prior_reservation_files']=={f'{s}/{n}.json':d.sha(LAB/s/(n+'.json')) for s in stages for n in ('schedule','blocks','freshness')}
    legacy=d.retained_history([m.legacy(b) for b in blocks],rows,STAGE)
    assert fresh['source_sets']=={b['id']:digest(ordinary(b)) for b in blocks}
    assert fresh['content_hashes']=={b['id']:b['task_content_sha256'] for b in blocks}
    plans={b['id']:digest(('six',''.join(str(int(bit)) for bit in shape(ordinary(b)['planning/constraints.json'])))) for b in blocks if b['family']=='planning'}
    assert plans==fresh['new_graphs']
    assert fresh['grid']==dict(price=[0,3,8,17],quantity=[0,1,2,5,17,25],discount=[0,2,9,30])
    prior_fresh=d.read(previous.STAGE/'freshness.json')
    known=set(prior_fresh['known_prior_debug_vector_sha256'])|set(prior_fresh['new_debug_vectors'].values())
    assert set(fresh['known_prior_debug_vector_sha256'])==known
    outcomes={};bills={};surfaces={}
    template=d.engine(d.MODEL/'server/selected-template.jinja')
    byid={b['id']:b for b in blocks}
    for row in rows:
        b=byid[row['block_id']];f=b['family'];assert b['prompt']==expected[f] and not b['present'] and not b['incomplete']
        a=previous.render(base[f],b,template);z=previous.render(expected[f],b,template)
        assert (a==z)==(f!='verification') and common['initial_render_sha256'][row['id']]==m.HASH(z)
        surfaces[row['id']]=dict(family=f,v5_initial_render_sha256=m.HASH(a),v6_initial_render_sha256=m.HASH(z))
        if f=='verification':
            answer,_=contract.prior.oracle.derive(ordinary(b))
            assert d.same(answer,b['researcher_expected_answer']) and answer['missing_fields']==[] and type(answer['ready']) is bool
            assert all(type(x) is bool for x in answer['checks'].values())
            outcomes[b['id']]=answer
        elif f=='debugging':
            old=m.legacy(b);r=b['repair_rule'];n,calc=m.rule(b)
            assert d.case_check(old,False)['ordinary_oracle']==b['researcher_expected_answer']
            def sig(x):return digest([calc(*t,x) for t in product(fresh['grid']['price'],fresh['grid']['quantity'],fresh['grid']['discount'])])
            band=next(available for br in (range(14,18),range(18,22),range(22,26)) if (available:=[v for v in br if sig(v) not in known]))
            assert band==fresh['available_coefficients_in_first_nonexhausted_band_by_rule'][str(r)] and n in band
            assert fresh['new_debug_vectors'][b['id']]==sig(n)
            receipts={};name,args=ROUTES[b['mechanism']]
            for label,case in (('prior_material',old),('candidate_material',b)):
                files=ordinary(case);expr=case['researcher_expected_answer']['expression']
                receipts[label]=dict(ordinary_source_sha256=digest(files),task_content_sha256=case['task_content_sha256'],
                        spec_read_result_sha256=digest(dict(status='ok',payload=files[m.meta.SOURCES[0]])),
                        implementation_read_result_sha256=digest(dict(status='ok',payload=files[m.meta.SOURCES[1]])),
                        shortcut_status='unavailable',exact_route=dict(tool=name,arguments=args),
                        shortcut_result_sha256=digest(dict(status='unavailable',payload=None)),
                        public_witness_result_sha256=digest(dict(status='ok',payload=m.repair(case,expr,public=True))))
            assert d.same(receipts,fresh['debug_source_and_target_bindings'][b['id']])
            bills[b['id']]=dict(rule=r,coefficient=n,vector=sig(n))
    assert {r['rule'] for r in bills.values()}=={4,5,7}
    assert Counter(tuple(sorted(k for k,s in r['checks'].items() if not s)) for r in outcomes.values())==Counter(((),('row_count',),('total',)))
    return dict(**common,normalized_sources=legacy,billing=bills,verification=outcomes,surfaces=surfaces)

def equivalence():
    old=previous.equivalence();assert d.same(old,d.read(previous.STAGE/'equivalence-review.json'))
    receipt=d.read(STAGE/'equivalence.json');orig=d.read(previous.STAGE/'equivalence.json');witness=design()
    for key in ('qualification_configuration','selected_template_sha256','source_location_sentence','specification_metadata','carried_gate_inputs','original_shared_operator_sha256'):
        assert d.same(receipt[key],orig[key])
    assert receipt['verification_contract']==contract.candidate('complete')
    assert receipt['development_prompt_sha256']==m.HASH(contract.candidate('complete')) and receipt['development_reservation_sha256']==d.sha(contract.STAGE/'blocks.json')
    assert receipt['stage_resource_binding_receipts']=={STAGE.name:d.sha(STAGE/'freshness.json')}
    assert receipt['new_actor_surfaces']=={STAGE.name:witness['surfaces']}
    return dict(reviewer=d.REVIEWER,accepted=True,scope='table_gate_input_equivalence',
                configuration=old['configuration'],verified_gates=old['verified_gates'],actual_model_inputs=old['actual_model_inputs'],
                previous_table_receipt_sha256=d.sha(previous.STAGE/'equivalence-review.json'),equivalence_sha256=d.sha(STAGE/'equivalence.json'),
                resulting_qualification_surfaces=witness['surfaces'])

def preflight():
    assert not (STAGE/'evidence').exists()
    spec=d.bindings(STAGE);p=d.bindings(contract.STAGE)
    prev=d.read(contract.prior.STAGE/'outcomes.json');last=d.read(contract.STAGE/'outcomes.json')
    assert d.same(prev,contract.prior.outcomes()) and prev['eligible_for_fresh_confirmation'] is False
    assert d.same(last,contract.outcomes()) and last['eligible_for_fresh_confirmation'] and last['first_attempts']==16 and last['independently_reconciled']
    eq=equivalence();assert d.same(eq,d.read(STAGE/'equivalence-review.json'))
    assert spec['configuration']==p['configuration'] and spec['input_refusal_recording']==p['input_refusal_recording'] and spec['shard_size']==3
    deps=dict(p['prerequisite_decisions'],**{contract.STAGE.name:d.sha(contract.STAGE/'outcomes.json')});assert spec['prerequisite_decisions']==deps
    repair=dict(p['repair'],scope='verification_explicit_contract',verification_complete_prompt=contract.candidate('complete'),
                verification_development_outcomes_sha256=deps[contract.STAGE.name],verification_equivalence_sha256=eq['equivalence_sha256'],
                verification_equivalence_review_sha256=d.sha(STAGE/'equivalence-review.json'))
    assert d.same(spec['repair'],repair) and all(spec['files'][k]==v for k,v in p['files'].items())
    for path in [*(STAGE/'review').glob('*.py'),*(contract.STAGE/'evidence').glob('*/seal.json'),contract.STAGE/'outcomes.json',
                 previous.STAGE/'review/field_gates.py',previous.STAGE/'equivalence-review.json',STAGE/'equivalence-review.json']:
        assert spec['files'][str(path.relative_to(LAB))]==d.sha(path)
    assets=d.read(d.MODEL/'planned-config.json')['assets']
    for k in ('model','server'):assert d.filehash(Path(assets[k+'_path']))==assets[k+'_sha256']
    return dict(**design(),gate=STAGE.name,reviewer=d.REVIEWER,accepted=True,live_model_requests=0,prerequisite_decisions=deps,
                freeze_sha256=d.sha(STAGE/'freeze.json'),schedule_sha256=d.sha(STAGE/'schedule.json'),repair=repair,input_refusal_recording=spec['input_refusal_recording'])

def shard(i):return m.check_shard(STAGE,i,previous.score)

def outcomes():
    assert {p.name for p in (STAGE/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,6)}
    shards=[shard(i) for i in range(1,6)];rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(STAGE/'schedule.json')]
    return dict(gate=STAGE.name,reviewer=d.REVIEWER,first_attempts=15,recording_reconciled=True,freeze_sha256=d.sha(STAGE/'freeze.json'),
                approval_sha256=d.sha(STAGE/'approval.json'),**m.qualification_grade(STAGE,rows),shards=shards)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('mode',choices=('design','equivalence','preflight','shard','outcomes'))
    cli.add_argument('n',nargs='?',type=int,choices=range(1,6));args=cli.parse_args()
    if args.mode=='shard' and args.n is None:cli.error('supply shard number')
    print(json.dumps(dict(design=design,equivalence=equivalence,preflight=preflight,shard=lambda:shard(args.n),outcomes=outcomes)[args.mode](),indent=2,allow_nan=False))
