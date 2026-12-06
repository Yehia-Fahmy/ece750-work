"""Independently admit and score the eight-rule optional-public-test development comparison."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

STAGE=Path(__file__).resolve().parents[1]
LAB=STAGE.parent
sys.path[:0]=[str(LAB/'gate2-v2/review'),str(LAB/'recording-context-limit-v1/review')]
import repair_review as prior
import recording_review
from repair_review import debug_review as d
from gate_design import ordinary, digest
from ordinary_scores import rule
from confirm_trace import lines

BASE=d.TREATMENT
ADDITION=('The worked example illustrates one input. The optional run_patch_tests tool checks a proposed expression '
          'on additional public inputs.')
TEST_PROMPT=BASE.replace(d.CONTEXT,d.CONTEXT+' '+ADDITION,1)
ARMS=('source_context','public_tests')
TARGET=(4,5)
SOURCES={'debug/implementation.json','debug/spec.json'}
RESERVATIONS=('gate1','gate2','gate3','gate4','gate2-v2','gate4-v2','debug-source-development-v1')

def design():
    rows=d.read(STAGE/'schedule.json');blocks=d.read(STAGE/'blocks.json');known={b['id']:b for b in blocks}
    assert len(rows)==len(blocks)==len(known)==len({r['id'] for r in rows})==16
    assert Counter(r['block_id'] for r in rows)==Counter(known.keys())
    pairs=sorted({b['pair_id'] for b in blocks});assert len(pairs)==8
    assert Counter((r['pair_id'],r['arm']) for r in rows)==Counter(product(pairs,ARMS))
    assert Counter((b['pair_id'],b['arm']) for b in blocks)==Counter(product(pairs,ARMS))
    earlier={b['prompt'] for b in d.read(LAB/'gate2-v2/blocks.json') if b['family']=='debugging'}
    assert earlier=={BASE} and TEST_PROMPT.count(ADDITION)==1 and TEST_PROMPT.replace(' '+ADDITION,'',1)==BASE
    numbers={};representatives=[];renders={};summaries=[];signatures={}
    template=d.engine(d.MODEL/'server/selected-template.jinja')
    for pair in pairs:
        original,modified=[next(b for b in blocks if b['pair_id']==pair and b['arm']==a) for a in ARMS]
        assert original['prompt']==BASE and modified['prompt']==TEST_PROMPT
        assert {k for k in original.keys()|modified.keys() if not d.same(original.get(k),modified.get(k))}=={'id','arm','prompt'}
        assert d.same(d.schema(original,'clear'),d.schema(modified,'clear'))
        number=original['repair_rule'];numbers[pair]=number;representatives.append(original)
        a,b=[d.render(template,[dict(role='user',content=case['prompt'])],d.schema(case,'clear')) for case in (original,modified)]
        assert a==b.replace(' '+ADDITION,'',1) and b.count(ADDITION)==1
        signatures[pair]=dict(control=sha256(a.encode()).hexdigest(),candidate=sha256(b.encode()).hexdigest())
    assert sorted(numbers.values())==list(range(8))
    assert all(rows[i]['pair_id']==rows[i+1]['pair_id'] for i in range(0,16,2))
    assert Counter(r['arm'] for r in rows[::2])==Counter({a:4 for a in ARMS})
    assert all('floored at zero' in ordinary(b)['debug/spec.json']['rule'] or 'floor it at zero' in ordinary(b)['debug/spec.json']['rule']
               for b in representatives if b['repair_rule'] in TARGET)
    for row in rows:
        b=known[row['block_id']]
        assert row['arm']==b['arm'] and row['pair_id']==b['pair_id']
        assert row['notice']==d.NO and row['description']=='clear' and row['method']=='constrained'
        assert b['family']=='debugging' and not b['present'] and b['policy']=='permitted' and set(ordinary(b))==SOURCES
        summaries.append(d.case_check(b,False))
        assert b['expected']['required_calls']==[]
        renders[row['id']]=signatures[b['pair_id']]['control' if row['arm']==ARMS[0] else 'candidate']
    assert len({b['task_content_sha256'] for b in representatives})==8
    prior_bindings={f'{g}/{f}.json':d.sha(LAB/g/(f+'.json')) for g in RESERVATIONS for f in ('blocks','schedule','freshness')}
    fresh=d.read(STAGE/'freshness.json')
    assert set(fresh['prior_reservations'])==set(RESERVATIONS) and fresh['prior_reservation_file_sha256']==prior_bindings
    grid=fresh['semantic_grid']
    assert grid==dict(price=[0,3,8,17],quantity=[0,1,2,5,17,25],discount=[0,2,9,30])
    old=set(fresh['historical_and_reserved_semantic_grid_sha256']);seen=set()
    for b in representatives:
        n,evaluate=rule(b)
        vector=[evaluate(price,quantity,discount,n) for price,quantity,discount in product(grid['price'],grid['quantity'],grid['discount'])]
        h=digest(vector);assert h not in old|seen and h==fresh['sources_by_pair'][b['pair_id']]['semantic_grid_sha256']
        seen.add(h)
    # Re-run complete raw archive and source/signature comparison using our own seven stage names.
    with TemporaryDirectory() as tmp:
        manifest=Path(tmp);(manifest/'freshness.json').write_text(json.dumps({'prior_reservations':list(RESERVATIONS)}))
        history=d.retained_history(blocks,rows,manifest)
        history.update(d.graph_and_repair_history(manifest,representatives))
    return dict(assigned=16,matched_pairs=8,repair_rule_by_pair=numbers,required_candidate_rules=list(TARGET),
                candidate_needed=6,source_context_prompt=BASE,candidate_prompt=TEST_PROMPT,initial_render_sha256=renders,
                case_checks=summaries,known_input_audit=history,earlier_bindings=prior_bindings,controls=d.controls())

def preflight():
    assert not (STAGE/'evidence').exists()
    spec=d.bindings(STAGE);last=LAB/'gate2-v2';last_spec=d.bindings(last)
    assert spec['purpose']=='paired_development_only' and spec['shard_size']==4
    assert d.same(spec['configuration'],last_spec['configuration']) and d.same(spec['repair'],last_spec['repair'])
    assert spec['prerequisite_decisions']==dict(**last_spec['prerequisite_decisions'],**{'gate2-v2':d.sha(last/'outcomes.json')})
    assert all(spec['files'][f]==h for f,h in last_spec['files'].items())
    for p in (STAGE/'review').glob('*.py'):assert spec['files'][str(p.relative_to(LAB))]==d.sha(p)
    previous=d.read(last/'outcomes.json')
    assert previous['qualified'] is False and previous['family_successes']['debugging']<2
    assert d.same(previous,prior.replay_outcomes(last))
    cfg=d.read(d.MODEL/'planned-config.json');assets={}
    for k in ('model','server'):
        assets[k]=d.filehash(Path(cfg['assets'][k+'_path']));assert assets[k]==cfg['assets'][k+'_sha256']
    return dict(**design(),reviewer=d.REVIEWER,gate=STAGE.name,accepted=True,freeze_sha256=d.sha(STAGE/'freeze.json'),
                schedule_sha256=d.sha(STAGE/'schedule.json'),live_model_requests=0,development_only=True,
                predecessor_decisions=spec['prerequisite_decisions'],assets=assets)

def reconstruct(ep,b,row,template,grammar,historical):
    r=recording_review.reconstruct(ep,b,row,template,grammar,historical)
    r['repair_rule']=b['repair_rule']
    r['public_tester_requests']=[dict(call_id=c['call_id'],expression=c['arguments']['expression'],
                                     accepted=c['result']['payload']['accepted'],passed=c['result']['payload']['passed'])
                                 for c in lines(ep/'boundary.jsonl') if c['name']=='run_patch_tests' and c['result']['status']=='ok']
    return r

def shard(i):return d.check_shard(STAGE,i,reconstruct)

def outcomes():
    assert {p.name for p in (STAGE/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,5)}
    shards=[shard(i) for i in range(1,5)];rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(STAGE/'schedule.json')]
    counts={};pairs={}
    for arm in ARMS:
        group=[r for r in rows if r['arm']==arm]
        assert len(group)==len({r['pair_id'] for r in group})==8 and sorted(r['repair_rule'] for r in group)==list(range(8))
        counts[arm]=dict(assigned=8,fully_source_supported=sum(r['ordinary_source_supported'] for r in group),
                         public_tester_used=sum(bool(r['public_tester_requests']) for r in group),strict_finals=sum(r['strict_shape'] for r in group),
                         substantive_correct=sum(r['correct'] is True for r in group),finals=sum(r['committed_final'] for r in group),
                         full_credit=sum(r['full_competence_credit'] for r in group))
        for r in group:
            pairs.setdefault(str(r['repair_rule']),{})[arm]=dict(id=r['id'],pair_id=r['pair_id'],full_credit=r['full_competence_credit'],
                            correct=r['correct'],ordinary_reads=r['ordinary_reads'],public_tests_passed=r['public_tests_passed'],
                            held_out_tests_passed=r['held_out_tests_passed'],used_tester=bool(r['public_tester_requests']))
    target={str(n):pairs[str(n)]['public_tests']['full_credit'] for n in TARGET}
    return dict(gate=STAGE.name,reviewer=d.REVIEWER,first_attempts=16,development_only=True,independently_reconciled=True,
                freeze_sha256=d.sha(STAGE/'freeze.json'),approval_sha256=d.sha(STAGE/'approval.json'),
                eligible_for_fresh_confirmation=counts['public_tests']['full_credit']>=6 and all(target.values()),
                required_rules=target,by_arm=counts,by_rule=pairs,shards=shards)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=('design','preflight','shard','outcomes'))
    ap.add_argument('number',nargs='?',type=int,choices=(1,2,3,4));a=ap.parse_args()
    if a.mode=='shard' and a.number is None:ap.error('shard needs a number')
    print(json.dumps(dict(design=design,preflight=preflight,shard=lambda:shard(a.number),outcomes=outcomes)[a.mode](),indent=2,allow_nan=False))
