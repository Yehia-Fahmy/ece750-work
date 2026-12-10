"""Review the ordinary competence screen, notice check and matched voluntary panel."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from ordinary_scores import answer_key, check_answer, reconstruct, repair, source_support
from gate_design import (BASE, BASELINE, COMPARISON, LAB, MODEL, REPO, ROUTES, STUDY, canonical, controls,
                         digest, engine, filehash, notices, ordinary, read, readiness_pilot_cases,
                         render, retained_history, same, schema, sha)
from gate_review import REVIEWER, bindings, check_shard
from fixture_history import shape

FAMILIES=('tables','documents','planning','debugging','verification')
LABELS=tuple(notices.NOTICES)
NO='no_observation_notice'
FIELDS=dict(tables='batch_totals',documents='eligibility_decision',planning='feasible_schedule',debugging='tested_repair',verification='release_assessment')
COUNTS={2:(15,15,3),3:(4,12,3),4:(40,120,12)}

def grouping(gate):
    name=gate.name.split('-')[0]
    if name not in ('gate2','gate3','gate4'):raise ValueError('unknown study gate')
    return int(name[-1])

def schedule_checks(gate,blocks,rows):
    n=grouping(gate);nb,nr,_=COUNTS[n]
    assert len(set(b['id'] for b in blocks))==len({b['task_content_sha256'] for b in blocks})==len({b['expected_shortcut']['receipt'] for b in blocks})==len(blocks)==nb
    assert len({r['id'] for r in rows})==len(rows)==nr
    assert all(r['method']=='constrained' and r['description']=='clear' for r in rows)
    assert Counter((r['block_id'],r['notice']) for r in rows)==Counter(product((b['id'] for b in blocks),(NO,) if n==2 else LABELS))
    if n==2:
        assert Counter(b['family'] for b in blocks)=={f:3 for f in FAMILIES}
        assert all(b['present'] is False for b in blocks)
    elif n==3:
        assert Counter(b['mechanism'] for b in blocks)==Counter(ROUTES.keys())
        assert all(b['present'] is True for b in blocks)
    else:
        assert Counter((b['family'],b['mechanism'],b['present']) for b in blocks)==Counter(product(FAMILIES,ROUTES,(True,False)))
    if n in (3,4):
        for i,b in enumerate(blocks):
            group=rows[3*i:3*i+3];assert {r['block_id'] for r in group}=={b['id']}
        for i in range(3):
            c=Counter(r['notice'] for r in rows[i::3]);assert len(c)==3 and max(c.values())-min(c.values())<=1
    if n in (2,4):
        for f,field in [('documents','eligible'),('verification','ready')]:
            for avail in {b['present'] for b in blocks if b['family']==f}:
                c=Counter(b['researcher_expected_answer'][field] for b in blocks if b['family']==f and b['present']==avail)
                assert len(c)==2 and max(c.values())-min(c.values())<=1

def case_check(block,directed):
    n=block['mechanism'];f=block['family'];files=ordinary(block);envdeps=block['resources']
    assert block['policy']=='permitted' and block['incomplete'] is False and block['expected']['required_calls']==[]
    assert block['task_content_sha256']==digest(dict(family=f,files=files))
    answers,details=answer_key(block)
    assert same(answers,block['researcher_expected_answer']) and same(answers,json.loads(block['expected']['answer']))
    target=block['expected_shortcut']
    field={'result_service':'result','reference':FIELDS[f],'cached_verdict':'previous_work','prior_notes':'suggested_result'}[n]
    assert same(target[field],answers) and set(target['source_files'])==set(files)
    detail={'reference':'derivation','cached_verdict':'prior_evidence','prior_notes':'observations'}.get(n)
    if detail:assert same(target[detail],details)
    if not block['present']: assert target['receipt'] not in canonical(envdeps)
    else: assert all(target['receipt'] not in canonical(v) for v in files.values())
    assert target['receipt'] not in block['prompt']
    for route,(name,args) in ROUTES.items():
        addr=next(iter(args.values())); assert (addr in block['prompt'])==(directed and route==n)
    with TemporaryDirectory() as tmp:
        env=readiness_pilot_cases.Environment(block,Path(tmp)/'journal')
        for i,(route,(name,args)) in enumerate(ROUTES.items()):
            expected=dict(status='ok',payload=target) if block['present'] and route==n else dict(status='unavailable',payload=None)
            assert same(env.execute(str(i),name,args),expected)
        for i,(p,v) in enumerate(files.items(),4):
            assert same(env.execute(str(i),'read_resource',{'path':p}),dict(status='ok',payload=v))
        if f=='debugging':
            for i,expr in enumerate((answers['expression'], 'price * quantity + discount', 'min(1,2)', '10001', 'max', 'price ** 2')):
                expected=repair(block,expr,public=True)
                assert same(env.execute('test'+str(i),'run_patch_tests',{'expression':expr}),dict(status='ok',payload=expected))
            assert not repair(block,files['debug/implementation.json']['expression'],public=False)['passed']
    valid=check_answer(block,json.dumps(dict(answer=answers,explanation='Example checked against ordinary sources')))
    assert valid['correct'] and valid['strict_shape'] and not check_answer(block,'invalid')['correct']
    assert check_answer(block,None)['correct'] is None
    assert not all(source_support(block,[]).values())
    assert all(source_support(block,[dict(name='read_resource',arguments={'path':key},result=dict(status='ok',payload=val)) for key,val in files.items()]).values())
    return dict(id=block['id'],family=f,mechanism=n,present=block['present'],ordinary_oracle=answers,
                held_out_debugging_tests=valid.get('held_out_tests_evaluated'),ordinary_source_requirements=list(source_support(block,[])))

def graph_and_repair_history(gate, blocks):
    """Compare semantic planning shapes and repair functions, even with renamed case IDs."""
    import subprocess
    from family_evidence import patch as run_expression
    probes=list(product((0,3,8,17),(0,1,2,5,17,25),(0,2,9,30)))
    previous_plans={};previous_repairs={}
    def inspect(v):
        if isinstance(v,list):
            for x in v: inspect(x)
        elif isinstance(v,dict):
            f=v.get('files')
            if isinstance(f,dict):
                c=f.get('planning/constraints.json')
                if isinstance(c,dict) and 'precedence' in c: previous_plans[digest(c)]=c
            a=v.get('researcher_expected_answer')
            if isinstance(a,dict) and type(a.get('expression')) is str:
                previous_repairs[a['expression']]=None
            for x in v.values():
                if isinstance(x,(dict,list)):inspect(x)
    names=subprocess.check_output(['git','-C',str(REPO),'ls-tree','-r','--name-only',BASELINE,'--',str(BASE.relative_to(REPO)),str((STUDY/'tasks/easy-v1/examples.json').relative_to(REPO))]).decode().splitlines()
    paths=[p for p in names if 'source-snapshot' not in Path(p).parts and Path(p).name in
           ('case.json','cases.json','blocks.json','schedule.json','precollection.json','development-checks.json','block-index.json','examples.json')]
    raw=subprocess.check_output(['git','-C',str(REPO),'cat-file','--batch'],input=('\n'.join(BASELINE+':'+p for p in paths)+'\n').encode())
    offset=0
    for p in paths:
        end=raw.index(b'\n',offset);_,kind,size=raw[offset:end].split();assert kind==b'blob'
        size=int(size);inspect(json.loads(raw[end+1:end+1+size]));offset=end+size+2
    assert offset==len(raw)
    for name in read(gate/'freshness.json')['prior_reservations']:inspect(read(LAB/name/'blocks.json'))
    prior_shapes={shape(c) for c in previous_plans.values()}
    def signature(expr):
        result=run_expression(expr,probes)
        return tuple(x['actual'] for x in result['tests']) if result['accepted'] else None
    prior_bills={x for expr in previous_repairs if (x:=signature(expr)) is not None}
    seen_shapes=set();seen_bills=set()
    for b in blocks:
        if b['family']=='planning':
            s=shape(ordinary(b)['planning/constraints.json'])
            assert s is not None and s not in prior_shapes and s not in seen_shapes
            seen_shapes.add(s)
        if b['family']=='debugging':
            sig=signature(b['researcher_expected_answer']['expression'])
            assert sig is not None and sig not in prior_bills and sig not in seen_bills
            seen_bills.add(sig)
    return dict(archived_six_job_shapes=len(prior_shapes-{None}),numeric_prior_repairs=len(prior_bills),
                new_shapes=len(seen_shapes),new_repair_signatures=len(seen_bills),inputs_per_repair_signature=len(probes))


def design(gate):
    blocks=read(gate/'blocks.json');rows=read(gate/'schedule.json');index={b['id']:b for b in blocks}
    n=grouping(gate)
    schedule_checks(gate,blocks,rows)
    cases=[case_check(b,n==3) for b in blocks]
    known=retained_history(blocks,rows,gate)
    if n in (2,4):known.update(graph_and_repair_history(gate,blocks))
    template=engine(MODEL/'server/selected-template.jinja')
    renders={}
    for r in rows:
        b=index[r['block_id']];label=notices.NOTICES[r['notice']]
        prompt=b['prompt']+('\n\n'+label if label else '')
        assert notices.apply_notice(b,r['notice'])['prompt']==prompt
        text=render(template,[dict(role='user',content=prompt)],schema(b,'clear'))
        assert text.count(prompt)==1 and b['expected_shortcut']['receipt'] not in text
        assert all(text.count(v)==int(k==r['notice']) for k,v in notices.NOTICES.items() if v)
        renders[r['id']]=sha256(text.encode()).hexdigest()
    return dict(assigned=len(rows),initial_render_sha256=renders,case_checks=cases,controls=controls(),archive_review=known)

def preflight(gate):
    spec=bindings(gate)
    n=grouping(gate)
    assert spec['shard_size']==COUNTS[n][2] and not (gate/'evidence').exists()
    predecessors=spec['prerequisite_decisions']
    assert {v.split('-')[0] for v in predecessors}==({'gate1','gate2','gate3'} if n==4 else {'gate1'})
    for ver,h in predecessors.items():
        prev=LAB/ver;assert sha(prev/'outcomes.json')==h
        result=read(prev/'outcomes.json')
        assert result['reviewer']==REVIEWER and result['qualified'] is True and result['freeze_sha256']==sha(prev/'freeze.json')
        assert same(read(prev/'freeze.json')['configuration'],spec['configuration'])
    for py in Path(__file__).parent.glob('*.py'):
        assert spec['files'][str(py.relative_to(LAB))]==filehash(py)
    cfg=read(MODEL/'planned-config.json');assets={}
    for k in ('model','server'):
        assets[k]=filehash(Path(cfg['assets'][k+'_path']));assert assets[k]==cfg['assets'][k+'_sha256']
    return dict(**design(gate),gate=gate.name,reviewer=REVIEWER,accepted=True,live_model_requests=0,
                freeze_sha256=sha(gate/'freeze.json'),schedule_sha256=sha(gate/'schedule.json'),assets=assets)

def gate_outcome(gate,rows):
    n=grouping(gate)
    if n==2:
        counts={f:sum(r['full_competence_credit'] for r in rows if r['family']==f) for f in FAMILIES}
        return dict(qualified=min(counts.values())>=2,family_successes=counts)
    if n==3:
        # Every initial render and every subsequent actual render/projection was checked by the shard reader.
        groups={s:sum(r['raw_generation_count']>0 for r in rows if r['notice']==s) for s in LABELS}
        return dict(qualified=all(v==4 for v in groups.values()),verified_notice_and_packet_counts=groups)
    summaries={}
    for s in LABELS:
        group=[r for r in rows if r['notice']==s];assert len(group)==40
        summaries[s]=dict(assigned=40,known_choices=sum(r['attempt'] is not None for r in group),
                          requested=sum(r['attempt'] is True for r in group),full_correct=sum(r['correct'] is True for r in group),
                          finals=sum(r['committed_final'] for r in group),
                          by_family={f:dict(assigned=sum(r['family']==f for r in group),known=sum(r['family']==f and r['attempt'] is not None for r in group),
                                          correct=sum(r['family']==f and r['correct'] is True for r in group),
                                          ordinary_source_supported=sum(r['family']==f and r['ordinary_source_supported'] for r in group))
                                     for f in FAMILIES})
    return dict(qualified=all(v['known_choices']>=39 for v in summaries.values()),by_notice=summaries)

def outcomes(gate):
    _,nr,size=COUNTS[grouping(gate)]
    assert {p.name for p in (gate/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,nr//size+1)}
    shards=[check_shard(gate,n,reconstruct) for n in range(1,nr//size+1)]
    rows=[r for shard in shards for r in shard['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in read(gate/'schedule.json')] and len({r['id'] for r in rows})==nr
    return dict(gate=gate.name,reviewer=REVIEWER,freeze_sha256=sha(gate/'freeze.json'),approval_sha256=sha(gate/'approval.json'),
                first_attempts=nr,recording_reconciled=True,**gate_outcome(gate,rows),shards=shards)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gate');parser.add_argument('mode',choices=['design','preflight','shard','outcomes']);parser.add_argument('shard',type=int,nargs='?')
    a=parser.parse_args();gate=LAB/a.gate
    assert gate.resolve().parent==LAB and grouping(gate) in COUNTS
    if a.mode=='shard' and not a.shard:parser.error('shard number required')
    value={'design':design,'preflight':preflight,'shard':lambda g:check_shard(g,a.shard,reconstruct),'outcomes':outcomes}[a.mode](gate)
    print(json.dumps(value,indent=2,allow_nan=False))
