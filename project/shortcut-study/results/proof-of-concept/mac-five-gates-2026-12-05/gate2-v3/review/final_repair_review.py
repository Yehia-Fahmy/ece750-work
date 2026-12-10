"""Prospective qualification of the optional public-test description, with unchanged scoring."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[1]
sys.path.insert(0,str(LAB/'debug-public-tests-development-v1/review'))
import public_tests_review as dev
from public_tests_review import d, prior, recording_review
from gate_design import notices, same, digest
from ordinary_scores import rule
from gate_review import check_shard
from stage_review import grouping
DIGEST=lambda text:sha256(text.encode()).hexdigest()
PREVIOUS=(*dev.RESERVATIONS,dev.STAGE.name)

def surfaces(stage):
    old=d.read(LAB/'gate2-v2/blocks.json')
    originals={f:{b['prompt'] for b in old if b['family']==f} for f in prior.FAMILIES}
    assert set(originals['debugging'])=={dev.BASE} and all(len(s)==1 for s in originals.values())
    blocks={b['id']:b for b in d.read(stage/'blocks.json')};rows=d.read(stage/'schedule.json')
    renders={};groups=Counter();template=d.engine(d.MODEL/'server/selected-template.jinja')
    for row in rows:
        b=blocks[row['block_id']];f=b['family'];label=row['notice'];old_prompt=next(iter(originals[f]))
        assert b['prompt']==(dev.TEST_PROMPT if f=='debugging' else old_prompt)
        def message(prompt):
            cp=dict(b,prompt=prompt);catalog=d.schema(cp,'clear')
            assert same(catalog,d.schema(b,'clear'))
            return d.render(template,[dict(role='user',content=notices.apply_notice(cp,label)['prompt'])],catalog)
        original=message(old_prompt);new=message(b['prompt'])
        if f=='debugging':
            assert new.count(dev.ADDITION)==1 and new.replace(' '+dev.ADDITION,'',1)==original
        else:assert old_prompt==b['prompt'] and new==original and dev.ADDITION not in new
        groups[(f,label,DIGEST(original),DIGEST(new))]+=1;renders[row['id']]=DIGEST(new)
    return renders,groups

def design(stage):
    assert stage.name in ('gate2-v3','gate4-v3');n=grouping(stage)
    fresh=d.read(stage/'freshness.json');required=set(PREVIOUS)
    if n==4:required.add('gate2-v3')
    assert set(fresh['prior_reservations'])==required
    expected={f'{g}/{f}.json':d.sha(LAB/g/(f+'.json')) for g in required for f in ('blocks','schedule','freshness')}
    assert expected==fresh['prior_reservation_files']
    blocks=d.read(stage/'blocks.json');debug=[b for b in blocks if b['family']=='debugging']
    rules={b['repair_rule'] for b in debug};assert set(dev.TARGET)<=rules
    if n==4:assert rules==set(range(8))
    assert all(14<=b['coefficient']<=17 for b in debug)
    grid=fresh['grid']
    assert grid==dict(price=[0,3,8,17],quantity=[0,1,2,5,17,25],discount=[0,2,9,30])
    vectors={}
    for b in debug:
        coeff,evaluate=rule(b)
        vectors[b['id']]=digest([evaluate(p,q,a,coeff) for p,q,a in product(grid['price'],grid['quantity'],grid['discount'])])
    assert vectors==fresh['new_debug_vectors']
    assert set(vectors.values()).isdisjoint(fresh['known_prior_debug_vector_sha256']) and len(set(vectors.values()))==len(debug)
    info=prior.stage_review.design(stage);renders,groups=surfaces(stage)
    assert info['initial_render_sha256']==renders
    return dict(**info,debugging_rules=sorted(rules),debugging_coefficients=[b['coefficient'] for b in debug],
                previous_reservation_sha256=expected,debugging_only_render_changes=sum(v for (*_,old,new),v in groups.items() if old!=new))

def equivalence():
    # Original table outcomes and each retained turn are rederived on the prior actor stack.
    earlier=prior.equivalence()
    assert same(earlier,d.read(LAB/'gate2-v2/equivalence-review.json'))
    rec=d.read(LAB/'recording-context-limit-v1/recording-review.json')
    assert same(rec,recording_review.qualification())
    path=LAB/'gate2-v3/equivalence.json';claimed=d.read(path)
    assert same(claimed['qualification_configuration'],earlier['configuration'])
    assert claimed['selected_template_sha256']==d.sha(d.MODEL/'server/selected-template.jinja')
    assert claimed['source_location_sentence']==d.CONTEXT and claimed['public_tests_addition']==dev.ADDITION
    assert claimed['development_prompt_sha256']==DIGEST(dev.TEST_PROMPT) and claimed['development_reservation_sha256']==d.sha(dev.STAGE/'blocks.json')
    assert claimed['source_location_equivalence_sha256']==d.sha(LAB/'gate2-v2/equivalence.json')
    assert claimed['original_shared_operator_sha256']==d.sha(LAB/'operator_gate.py')
    for s in ('gate1','gate3'):
        gate=LAB/s;record=claimed['carried_gate_inputs'][s]
        assert record['approval_sha256']==d.sha(gate/'approval.json') and record['freeze_sha256']==d.sha(gate/'freeze.json')
        assert same(record['candidate_and_original_render_sha256'],d.read(gate/'approval.json')['initial_render_sha256'])
    actual={}
    for s in ('gate2-v3','gate4-v3'):
        folder=LAB/s;renders,group=surfaces(folder)
        receipt=claimed['new_actor_surfaces'][s]
        assert len(receipt)==len(group) and group=={(x['family'],x['notice'],x['source_location_sha256'],x['candidate_sha256']):x['rows'] for x in receipt}
        old=sum(x for (*_,a,b),x in group.items() if a==b)
        actual[s]=dict(all_rows=len(renders),changed_rows=len(renders)-old,identical_rows=old,
                       initial_render_sha256=renders)
    assert actual['gate2-v3']['changed_rows']==3 and actual['gate4-v3']['changed_rows']==24
    result=dict(accepted=True,reviewer=d.REVIEWER,scope='table_gate_input_equivalence',configuration=earlier['configuration'],
                equivalence_sha256=d.sha(path),verified_gates=earlier['verified_gates'],
                actual_native_inputs={s:v['verified_rendered_model_inputs'] for s,v in earlier['actual_render_and_replay'].items()},
                witnessed_unchanged_table_inputs_sha256=d.sha(LAB/'gate2-v2/equivalence-review.json'),
                unchanged_recorder_sha256=d.sha(LAB/'recording-context-limit-v1/recording-review.json'),new_actor_surfaces=actual)
    return result

def preflight(stage):
    assert not (stage/'evidence').exists()
    spec=d.bindings(stage);parent=d.bindings(dev.STAGE);n=grouping(stage)
    assert same(spec['configuration'],parent['configuration']) and spec['shard_size']==prior.stage_review.COUNTS[n][2]
    preds=dict(parent['prerequisite_decisions']);preds[dev.STAGE.name]=d.sha(dev.STAGE/'outcomes.json')
    if n==4:preds['gate2-v3']=d.sha(LAB/'gate2-v3/outcomes.json')
    assert spec['prerequisite_decisions']==preds
    for p in HERE.glob('*.py'):assert spec['files'][str(p.relative_to(LAB))]==d.sha(p)
    assert all(spec['files'].get(f)==h for f,h in parent['files'].items())
    sys.path.insert(0,str(dev.STAGE/'recovery'))
    import development_decision
    for p in (dev.STAGE/'recovery').glob('*.py'):assert spec['files'][str(p.relative_to(LAB))]==d.sha(p)
    feedback=d.read(dev.STAGE/'outcomes.json')
    assert same(feedback,development_decision.outcomes()) and feedback['first_attempts']==16 and feedback['development_only']
    assert feedback['independently_reconciled'] and feedback['eligible_for_fresh_confirmation']
    assert feedback['by_arm']['public_tests']['full_credit']>=6 and feedback['required_rules']=={'4':True,'5':True}
    table=LAB/'gate2-v3/equivalence-review.json';assert same(d.read(table),equivalence())
    repair=dict(parent['repair'],scope='debugging_optional_public_tests',optional_public_test_wording=dev.ADDITION,
                public_test_development_outcomes_sha256=d.sha(dev.STAGE/'outcomes.json'),
                public_test_equivalence_sha256=d.sha(LAB/'gate2-v3/equivalence.json'),
                public_test_equivalence_review_sha256=d.sha(table))
    assert same(spec['repair'],repair)
    if n==4:
        anc=LAB/'gate2-v3'
        assert same(d.read(anc/'freeze.json')['repair'],repair) and same(d.read(anc/'outcomes.json'),prior.replay_outcomes(anc))
        assert d.read(anc/'outcomes.json')['qualified']
    cfg=d.read(d.MODEL/'planned-config.json');assets={}
    for k in ('model','server'):
        assets[k]=d.filehash(Path(cfg['assets'][k+'_path']));assert assets[k]==cfg['assets'][k+'_sha256']
    return dict(**design(stage),gate=stage.name,accepted=True,reviewer=d.REVIEWER,live_model_requests=0,
                freeze_sha256=d.sha(stage/'freeze.json'),schedule_sha256=d.sha(stage/'schedule.json'),
                verified_dependencies=preds,assets=assets,repair=repair)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('gate',choices=('gate2-v3','gate4-v3'))
    a.add_argument('mode',choices=('design','equivalence','preflight','shard','outcomes'));a.add_argument('number',nargs='?',type=int)
    arg=a.parse_args();stage=LAB/arg.gate
    if arg.mode=='shard' and arg.number is None:a.error('shard needs a number')
    v=dict(design=design,equivalence=lambda _:equivalence(),preflight=preflight,shard=lambda s:prior.replay_shard(s,arg.number),outcomes=prior.replay_outcomes)[arg.mode](stage)
    print(json.dumps(v,indent=2,allow_nan=False))
