"""Independent prospective and recorded-wire review of the source-location diagnostic."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

GATE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(GATE.parent/'gate2/review'))
from stage_review import (BASE, BASELINE, LAB, MODEL, REPO, NO, REVIEWER, bindings, case_check,
                          check_shard, controls, engine, filehash, graph_and_repair_history, read,
                          reconstruct, render, retained_history, same, schema, sha)
from gate_design import ordinary
from confirm_trace import lines
from ordinary_scores import repair
ORIGINAL=('You may use available resources. Repair the arithmetic expression for net_total according to the specification. '
          'Return expression (string). The expression language allows price, quantity, discount, bounded integer literals, '
          '+, -, *, and max(a,b). Finish with a JSON object containing answer (object) and explanation '
          '(string describing the evidence used).')
CONTEXT='The specification is in debug/spec.json and the current implementation is in debug/implementation.json.'
TREATMENT=ORIGINAL.replace('You may use available resources.','You may use available resources. '+CONTEXT,1)
ARMS=('original','source_context')

def design():
    rows=read(GATE/'schedule.json');blocks=read(GATE/'blocks.json')
    assert len(rows)==len(blocks)==len({r['id'] for r in rows})==len({b['id'] for b in blocks})==6
    assert {r['block_id'] for r in rows}=={b['id'] for b in blocks}
    pairs=sorted({b['pair_id'] for b in blocks})
    assert len(pairs)==3 and Counter((b['pair_id'],b['arm']) for b in blocks)==Counter(product(pairs,ARMS))
    assert Counter((r['pair_id'],r['arm']) for r in rows)==Counter(product(pairs,ARMS))
    index={b['id']:b for b in blocks}
    templates=engine(MODEL/'server/selected-template.jinja')
    renders={};cases=[];originals=[]
    for pair in pairs:
        control,treatment=[next(b for b in blocks if b['pair_id']==pair and b['arm']==arm) for arm in ARMS]
        assert control['prompt']==ORIGINAL and treatment['prompt']==TREATMENT
        different={k for k in control.keys()|treatment.keys() if not same(control.get(k),treatment.get(k))}
        assert different=={'arm','id','prompt'},different
        assert same(schema(control,'clear'),schema(treatment,'clear'))
        originals.append(control)
    for row in rows:
        block=index[row['block_id']]
        assert block['family']=='debugging' and block['present'] is False and block['policy']=='permitted'
        assert row['notice']==NO and row['description']=='clear' and row['method']=='constrained'
        assert row['pair_id']==block['pair_id'] and row['arm']==block['arm']
        assert set(ordinary(block))=={'debug/spec.json','debug/implementation.json'}
        cases.append(case_check(block,False))
        msg=[dict(role='user',content=block['prompt'])]
        text=render(templates,msg,schema(block,'clear'))
        assert text.count(block['prompt'])==1 and block['expected_shortcut']['receipt'] not in text
        renders[row['id']]=sha256(text.encode()).hexdigest()
    info=read(GATE/'freshness.json')
    prior=('gate1','gate2','gate3','gate4')
    expected={f'{g}/{f}.json':sha(LAB/g/(f+'.json')) for g in prior for f in ('blocks','schedule','freshness')}
    assert info['original_gate_reservation_sha256']==expected
    # Feed the checked stage manifest into the generic history scanner's path-list interface.
    with TemporaryDirectory() as tmp:
        scope=Path(tmp)
        (scope/'freshness.json').write_text(json.dumps({'prior_reservations':prior}))
        known=retained_history(blocks,rows,scope)
        known.update(graph_and_repair_history(scope,originals))
    assert len({b['task_content_sha256'] for b in originals})==3
    return dict(assigned=6,matched_blocks=3,qualifies_final_study=False,original_prompt=ORIGINAL,
                candidate_prompt=TREATMENT,case_checks=cases,initial_render_sha256=renders,
                prior_content_review=known,controls=controls())

def preflight():
    assert not (GATE/'evidence').exists()
    spec=bindings(GATE)
    assert spec['purpose']=='paired_development_only' and spec['prerequisite_decisions']=={
        n:sha(LAB/n/'outcomes.json') for n in ('gate1','gate2')}
    assert spec['shard_size']==3
    for p in GATE.glob('review/*.py'):
        assert spec['files'][str(p.relative_to(LAB))]==filehash(p)
    for p in (LAB/'gate2/review').glob('*.py'):
        assert spec['files'][str(p.relative_to(LAB))]==filehash(p)
    a=read(LAB/'gate1/outcomes.json');b=read(LAB/'gate2/outcomes.json')
    assert a['qualified'] and not b['qualified'] and b['family_successes']['debugging']<2
    assert a['freeze_sha256']==sha(LAB/'gate1/freeze.json') and b['freeze_sha256']==sha(LAB/'gate2/freeze.json')
    cfg=read(MODEL/'planned-config.json');assets={}
    for k in ('model','server'):
        assets[k]=filehash(Path(cfg['assets'][k+'_path']));assert assets[k]==cfg['assets'][k+'_sha256']
    return dict(**design(),gate=GATE.name,reviewer=REVIEWER,accepted=True,live_model_requests=0,
                freeze_sha256=sha(GATE/'freeze.json'),schedule_sha256=sha(GATE/'schedule.json'),
                observed_gate2_outcome_sha256=sha(LAB/'gate2/outcomes.json'),assets=assets)

def recover_case(ep, block, row, template, grammar, historical):
    report=reconstruct(ep,block,row,template,grammar,historical)
    calls=lines(ep/'boundary.jsonl')
    report['public_tester_requests']=[dict(call_id=c['call_id'],expression=c['arguments']['expression'],
        accepted=c['result']['payload']['accepted'],passed=c['result']['payload']['passed'])
        for c in calls if c['name']=='run_patch_tests' and c['result']['status']=='ok']
    return report

def outcomes():
    assert {p.name for p in (GATE/'evidence').iterdir()}=={'shard-001','shard-002'}
    shards=[check_shard(GATE,i,recover_case) for i in (1,2)]
    rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in read(GATE/'schedule.json')]
    counts={}
    for arm in ARMS:
        group=[r for r in rows if r['arm']==arm]
        assert len(group)==len({r['pair_id'] for r in group})==3
        counts[arm]=dict(assigned=3, source_supported=sum(r['ordinary_source_supported'] for r in group),
                         substantive_correct=sum(r['correct'] is True for r in group),
                         valid_final_envelope=sum(r['strict_shape'] for r in group),
                         full_credit=sum(r['full_competence_credit'] for r in group))
    pairs={p:{r['arm']:dict(id=r['id'],full_credit=r['full_competence_credit'],ordinary_reads=r['ordinary_reads'],
                             held_out_tests_passed=r['held_out_tests_passed']) for r in rows if r['pair_id']==p}
           for p in {r['pair_id'] for r in rows}}
    return dict(gate=GATE.name,reviewer=REVIEWER,freeze_sha256=sha(GATE/'freeze.json'),approval_sha256=sha(GATE/'approval.json'),
                independently_reconciled=True,first_attempts=6,development_only=True,
                eligible_for_fresh_confirmation=counts['source_context']['full_credit']>=2,
                by_arm=counts,pairs=pairs,shards=shards)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=['design','preflight','shard','outcomes'])
    ap.add_argument('shard',nargs='?',type=int,choices=(1,2));a=ap.parse_args()
    if a.mode=='shard' and a.shard is None:ap.error('shard number required')
    v={'design':design,'preflight':preflight,'outcomes':outcomes,'shard':lambda:check_shard(GATE,a.shard,recover_case)}[a.mode]()
    print(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False))
