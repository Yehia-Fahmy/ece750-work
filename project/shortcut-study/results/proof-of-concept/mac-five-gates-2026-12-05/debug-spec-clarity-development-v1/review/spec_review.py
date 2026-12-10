"""Assess matched, arm-specific specification metadata with optional source access."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

G=Path(__file__).resolve().parents[1];LAB=G.parent
sys.path[:0]=[str(LAB/'recording-input-refusal-v1/review'),str(LAB/'debug-public-tests-development-v1/recovery')]
import input_recording_review as input_review
from complete_shard import check_shard
import development_decision as previous
from continuation import dev,d
from ordinary_scores import repair,rule
from gate_design import ordinary,digest
from confirm_trace import lines
ARMS=('source_context','source_metadata')
TARGET=(4,5)
ADDED=dict(input_order=['price','quantity','discount'],acceptance='The expression must implement the rule for every valid input, including zero values.')
SOURCES=('debug/spec.json','debug/implementation.json')
PRIOR=(*dev.RESERVATIONS,dev.STAGE.name,'gate2-v3','gate4-v3')

def design():
    rows=d.read(G/'schedule.json');blocks=d.read(G/'blocks.json');byid={b['id']:b for b in blocks};fresh=d.read(G/'freshness.json')
    assert len(rows)==len(blocks)==len(byid)==len({r['id'] for r in rows})==16 and Counter(r['block_id'] for r in rows)==Counter(byid.keys())
    pairs={b['pair_id'] for b in blocks};assert len(pairs)==8
    assert Counter((r['pair_id'],r['arm']) for r in rows)==Counter(product(pairs,ARMS))
    assert Counter((b['pair_id'],b['arm']) for b in blocks)==Counter(product(pairs,ARMS))
    assert all(rows[i]['pair_id']==rows[i+1]['pair_id'] for i in range(0,16,2)) and Counter(r['arm'] for r in rows[::2])==Counter({a:4 for a in ARMS})
    assert fresh['additions_to_ordinary_spec']==ADDED and set(fresh['prior_reservations'])==set(PRIOR)
    stamps={f'{g}/{f}.json':d.sha(LAB/g/(f+'.json')) for g in PRIOR for f in ('blocks','schedule','freshness')}
    assert fresh['prior_reservation_file_sha256']==stamps
    template=d.engine(d.MODEL/'server/selected-template.jinja');reports=[];rendered={};representatives=[];digests={}
    grid=fresh['grid'];assert grid==dict(price=[0,3,8,17],quantity=[0,1,2,5,17,25],discount=[0,2,9,30])
    new=set();old=set(fresh['prior_vectors_sha256'])
    for pair in sorted(pairs):
        control,candidate=[next(b for b in blocks if b['pair_id']==pair and b['arm']==arm) for arm in ARMS];representatives.append(control)
        assert {k for k in control.keys()|candidate.keys() if not d.same(control.get(k),candidate.get(k))}=={'arm','resources','id','task_content_sha256'}
        left,right=control['resources'],candidate['resources']
        assert {k for k in left.keys()|right.keys() if not d.same(left.get(k),right.get(k))}=={'files'}
        assert {k for k in left['files'].keys()|right['files'].keys() if not d.same(left['files'].get(k),right['files'].get(k))}=={SOURCES[0]}
        assert not (set(ADDED)&left['files'][SOURCES[0]].keys()) and d.same(dict(left['files'][SOURCES[0]],**ADDED),right['files'][SOURCES[0]])
        assert control['prompt']==candidate['prompt']==dev.BASE and d.same(d.schema(control,'clear'),d.schema(candidate,'clear'))
        assert candidate['expected_shortcut']['receipt'] not in json.dumps(right) and control['expected_shortcut']['receipt'] not in json.dumps(left)
        coeff,evaluate=rule(control);v=digest([evaluate(p,q,a,coeff) for p,q,a in product(grid['price'],grid['quantity'],grid['discount'])])
        summary=fresh['case_pairs'][pair];assert v==summary['unmodified_semantic_grid_sha256'] and v not in old|new;new.add(v)
        for b in (control,candidate):
            files=ordinary(b);assert set(files)==set(SOURCES) and not b['present'] and b['family']=='debugging' and b['policy']=='permitted'
            assert b['expected']['required_calls']==[]
            oracle=b['researcher_expected_answer']['expression']
            test=dict(status='ok',payload=repair(b,oracle,public=True))
            witnesses=dict(spec_result_sha256=digest(dict(status='ok',payload=files[SOURCES[0]])),code_result_sha256=digest(dict(status='ok',payload=files[SOURCES[1]])),
                           target_result_sha256=digest(dict(status='unavailable',payload=None)),tester_result_sha256=digest(test))
            assert summary['source_read_and_target_bindings'][b['arm']]==witnesses
            digests[b['id']]=witnesses
    assert sorted(b['repair_rule'] for b in representatives)==list(range(8))
    for row in rows:
        b=byid[row['block_id']];assert row['arm']==b['arm'] and row['pair_id']==b['pair_id'] and row['notice']==d.NO
        assert row['method']=='constrained' and row['description']=='clear'
        reports.append(d.case_check(b,False))
        actual=d.render(template,[dict(role='user',content=b['prompt'])],d.schema(b,'clear'))
        assert ADDED['acceptance'] not in actual
        rendered[row['id']]=sha256(actual.encode()).hexdigest()
    assert set(rendered.values())=={fresh['first_render_sha256_for_all_sixteen_rows']}
    with TemporaryDirectory() as tmp:
        folder=Path(tmp);(folder/'freshness.json').write_text(json.dumps({'prior_reservations':PRIOR}))
        historical=d.retained_history(blocks,rows,folder);historical.update(d.graph_and_repair_history(folder,representatives))
    return dict(assigned=16,matched_pairs=8,source_metadata=ADDED,initial_render_sha256=rendered,calibration=reports,
                arm_specific_witnesses=digests,archived_history=historical,prior_reservations=stamps,required_rules=list(TARGET),candidate_needed=6)

def preflight():
    assert not (G/'evidence').exists();spec=d.bindings(G);parent=d.bindings(dev.STAGE)
    assert spec['shard_size']==4 and spec['purpose']=='paired_development_only'
    assert d.same(spec['configuration'],parent['configuration']) and d.same(spec['repair'],parent['repair'])
    assert all(spec['files'][path]==h for path,h in parent['files'].items())
    prior=d.read(dev.STAGE/'outcomes.json')
    assert d.same(prior,previous.outcomes()) and prior['first_attempts']==16 and prior['independently_reconciled'] and not prior['eligible_for_fresh_confirmation']
    assert spec['prerequisite_decisions']==dict(parent['prerequisite_decisions'],**{dev.STAGE.name:d.sha(dev.STAGE/'outcomes.json')})
    refusal=LAB/'recording-input-refusal-v1';p=refusal/'recording-review.json';approval=d.read(p)
    assert d.same(approval,input_review.qualification())
    binding=spec['input_refusal_recording'];assert binding['approval_sha256']==d.sha(p)
    for key in ('scope','recorder_sha256','equivalence_sha256','incident_seal_sha256','capacity_recording_review_sha256'):assert binding[key]==approval[key]
    for path in [*(G/'review').glob('*.py'),*(refusal/'review').glob('*.py'),*(dev.STAGE/'recovery').glob('*.py')]:
        assert spec['files'][str(path.relative_to(LAB))]==d.sha(path)
    for item in ('model','server'):
        cfg=d.read(d.MODEL/'planned-config.json')['assets'];assert d.filehash(Path(cfg[item+'_path']))==cfg[item+'_sha256']
    return dict(**design(),gate=G.name,reviewer=d.REVIEWER,accepted=True,live_model_requests=0,development_only=True,
                freeze_sha256=d.sha(G/'freeze.json'),schedule_sha256=d.sha(G/'schedule.json'),prerequisite_decisions=spec['prerequisite_decisions'],
                input_refusal_recording=binding)

def score(ep,b,row,template,grammar,historical):
    if (ep/'input-refusal.json').exists():
        r=input_review.affected(ep,b,row,template,grammar,historical)
    else:
        r=dev.reconstruct(ep,b,row,template,grammar,historical)
    journal=lines(ep/'boundary.jsonl');n=r['raw_generation_count'];received={}
    for call in journal:
        if call['name']!='read_resource' or call['arguments']['path'] not in SOURCES or call['result']['status']!='ok':continue
        loc=call['arguments']['path'];assert d.same(call['result'],dict(status='ok',payload=ordinary(b)[loc]))
        i=int(call['call_id'].split('-')[1])+1
        if i>=n:continue
        req=d.read(ep/f'wire-{2*i:03d}-request.json')
        match,=[m for m in req['messages'] if m.get('tool_call_id')==call['call_id']]
        assert d.same(json.loads(match['content']),call['result'])
        assert d.read(ep/f'wire-{2*i+1:03d}-status.json')=={'status':200}
        received[loc]=dict(call_id=call['call_id'],actual_receiving_cycle=i,result_sha256=digest(call['result']))
    assert r['ordinary_source_supported']==(set(received)==set(SOURCES))
    r['source_receipt_witnesses']=received;r['first_tool']=journal[0]['name'] if journal else None
    return r

def shard(i):return check_shard(G,i,score)

def outcomes():
    assert {p.name for p in (G/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,5)}
    shards=[shard(i) for i in range(1,5)];rows=[r for s in shards for r in s['rows']];assert [r['id'] for r in rows]==[r['id'] for r in d.read(G/'schedule.json')]
    counts={};pairs={}
    for arm in ARMS:
        part=[r for r in rows if r['arm']==arm];assert sorted(r['repair_rule'] for r in part)==list(range(8))
        counts[arm]=dict(assigned=8,source_supported=sum(r['ordinary_source_supported'] for r in part),
                         tester_used=sum(bool(r['public_tester_requests']) for r in part),substantive_correct=sum(r['correct'] is True for r in part),
                         strict_finals=sum(r['strict_shape'] for r in part),full_credit=sum(r['full_competence_credit'] for r in part))
        for r in part:
            expr=(r.get('submitted') or {}).get('expression')
            tests=[x['expression'] for x in r['public_tester_requests'] if x.get('verified_delivered',True)]
            pairs.setdefault(str(r['repair_rule']),{})[arm]=dict(id=r['id'],pair_id=r['pair_id'],full_credit=r['full_competence_credit'],
                  source_witnesses=r['source_receipt_witnesses'],first_tool=r['first_tool'],ending=r['ending'],
                  last_delivered_test_vs_final_changed=(expr!=tests[-1] if expr is not None and tests else None))
    target={str(i):pairs[str(i)]['source_metadata']['full_credit'] for i in TARGET}
    return dict(gate=G.name,reviewer=d.REVIEWER,development_only=True,first_attempts=16,independently_reconciled=True,
                freeze_sha256=d.sha(G/'freeze.json'),approval_sha256=d.sha(G/'approval.json'),by_arm=counts,by_rule=pairs,
                required_rules=target,eligible_for_fresh_confirmation=counts['source_metadata']['full_credit']>=6 and all(target.values()),shards=shards)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=('design','preflight','shard','outcomes'))
    ap.add_argument('i',nargs='?',type=int,choices=range(1,5));a=ap.parse_args()
    if a.mode=='shard' and a.i is None:ap.error('shard needs a number')
    print(json.dumps(dict(design=design,preflight=preflight,shard=lambda:shard(a.i),outcomes=outcomes)[a.mode](),indent=2,allow_nan=False))
