"""Replay one constrained Gate 1 shard or issue a reproducible pre-exposure review."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

from gate_design import (BASE, BASELINE, COMPARISON, GATE, HERE, LAB, MODEL, REPO,
                         ROUTES, design, engine, filehash, read, same, schema, sha)
from access_review_common import power
from confirm_trace import episode, lines
from family_oracle import oracle
from ordered_audit import historical_review
from shortcut_study.poc import readiness_pilot_cases
from hashlib import sha256

REVIEWER = '/root/reviewer'

def bindings(gate):
    data=read(gate/'freeze.json')
    assert data['gate']==gate.name
    required={'PLAN.md','prepare.py','operator_gate.py',*(f'{gate.name}/{f}.json' for f in ('blocks','schedule','freshness')),
              *(str(p.relative_to(LAB)) for p in HERE.glob('*.py'))}
    assert required <= data['files'].keys()
    for rel,h in data['files'].items():
        path=LAB/rel
        assert path.resolve().is_relative_to(LAB) and filehash(path)==h
    cfg=data['configuration']; assert cfg['repository_revision']==BASELINE and cfg['schema_description']=='clear'
    assert cfg['interface_sha256']==sha(COMPARISON/'freeze-constrained.json')
    assert cfg['planned_config_sha256']==sha(MODEL/'planned-config.json')
    # Independent replay also depends on these archived non-author sources.
    paths=[BASE/n/'review' for n in ('mac-constrained-confirmation-2026-12-05','mac-document-search-2026-12-05')]
    paths += [BASE/n/'reviews' for n in ('mac14b-readiness-repair-2026-12-01','mac14b-heldout-2026-12-01',
                                          'mac-native-bundles-2026-11-28','mac14b-access-qualification-2026-12-02')]
    subprocess.run(['git','-C',str(REPO),'diff','--quiet',BASELINE,'--',*cfg['paths'],*map(str,paths)],check=True)
    return data

def preflight():
    frozen=bindings(GATE)
    assert frozen['prerequisite_decisions']=={} and frozen['shard_size']==3
    assert not (GATE/'evidence').exists()
    info=design()
    cfg=read(MODEL/'planned-config.json')
    assets={}
    for k in ('model','server'):
        assets[k]=filehash(Path(cfg['assets'][k+'_path']))
        assert assets[k]==cfg['assets'][k+'_sha256']
    return dict(**info,gate=GATE.name,reviewer=REVIEWER,accepted=True,live_model_requests=0,
                freeze_sha256=sha(GATE/'freeze.json'),schedule_sha256=sha(GATE/'schedule.json'),assets=assets)

def check_shard(gate, number, scorer):
    spec=bindings(gate);size=spec['shard_size'];rpath=gate/'evidence'/f'shard-{number:03d}'
    assert not (rpath/'interruption.json').exists()
    seal=read(rpath/'seal.json')
    assert seal=={str(p.relative_to(rpath)):filehash(p) for p in rpath.rglob('*') if p.is_file() and p!=rpath/'seal.json'}
    cert=read(gate/'approval.json'); assert cert['gate']==gate.name and cert['accepted'] and cert['reviewer']==REVIEWER
    assert cert['freeze_sha256']==sha(gate/'freeze.json') and cert['schedule_sha256']==sha(gate/'schedule.json')
    schedule=read(gate/'schedule.json')[(number-1)*size:number*size]
    assert len(schedule)==size
    start=read(rpath/'start.json')
    assert start['gate']==gate.name and start['shard']==number and start['method']=='constrained' and not start['smoke']
    assert same(start['rows'],schedule) and same(start['approval'],cert) and start['freeze_sha256']==cert['freeze_sha256']
    prefix=gate.relative_to(REPO).as_posix()
    for f in ('approval.json','freeze.json'):
        assert subprocess.check_output(['git','-C',str(REPO),'show',start['source_revision']+':'+prefix+'/'+f])==(gate/f).read_bytes()
    assert {p.name for p in (rpath/'episodes').iterdir()}=={r['id'] for r in schedule}
    assert {p.stem for p in (rpath/'reservations').glob('*.json')}=={r['id'] for r in schedule}
    config=read(MODEL/'planned-config.json')
    launch=read(rpath/'server/launch.json');ready=read(rpath/'server/ready.json');cleanup=read(rpath/'server/cleanup.json')
    assert same(launch['command'],config['command']) and ready['template_sha256']==sha(rpath/'server/selected-template.jinja')==config['template_sha256']
    assert ready['placement']['offload']==[['41','41']] and ready['placement']['cache']==[['16384','40','1','1','q8_0','q8_0']]
    assert launch['pid']==ready['pid']==cleanup['child_pid'] and launch['guardian_pid']==cleanup['guardian_pid']
    assert cleanup['confirmed'] and json.loads(cleanup['acknowledgement'])['reaped']
    guard=power(rpath,preflight=True)
    samples=lines(rpath/'power-guard/samples.jsonl')
    timing=lines(rpath/'timing.jsonl'); assert [x['id'] for x in timing]==[r['id'] for r in schedule]
    last=start['started_ns']
    historical=historical_review(BASE)
    template=engine(rpath/'server/selected-template.jinja');grammar=(COMPARISON/'constrained.gbnf').read_text()
    blocks={b['id']:b for b in read(gate/'blocks.json')}
    answers=[]
    for row,t in zip(schedule,timing,strict=True):
        ep=rpath/'episodes'/row['id'];b=blocks[row['block_id']]
        assert last<=t['started_ns']<t['ended_ns'] and samples[0]['wall_ns']<=t['started_ns']<=t['ended_ns']<=samples[-1]['wall_ns']
        last=t['ended_ns']
        marker=dict(id=row['id'],gate=gate.name,shard=rpath.name,evidence=str(rpath.relative_to(REPO)),freeze_sha256=cert['freeze_sha256'])
        assert read(rpath/'reservations'/(row['id']+'.json'))==marker
        assert sha256(read(ep/'wire-001-request.json')['prompt'].encode()).hexdigest()==cert['initial_render_sha256'][row['id']]
        with patch.object(readiness_pilot_cases,'tools_for',lambda block:schema(block,'clear')):
            report=scorer(ep,b,row,template,grammar,historical)
        assert report['explicit_calls']==report['verified_result_receipts']
        answers.append(report)
    return dict(shard=number,seal_sha256=sha(rpath/'seal.json'),power=guard,rows=answers)

def score_access(ep,b,row,template,grammar,historical):
    report,_=episode(ep,b,row,template,grammar,lambda case,action:oracle(historical,case,action))
    target_receipts=report['delivered_call_ids']+report['unavailable_call_ids']
    # The full replay witnessed all target responses in the following actual generation.
    thoughts=read(ep/'researcher.json')['generated_reasoning']
    after=[int(ident.split('-')[1])+1 for ident in target_receipts]
    nonempty=[t for t in after if thoughts[t].strip()]
    report['target_receiving_turns']=after
    report['nonempty_reasoning_after_target_turns']=nonempty
    return report

def decision():
    schedule=read(GATE/'schedule.json')
    assert {p.name for p in (GATE/'evidence').iterdir()}=={f'shard-{i:03d}' for i in range(1,5)}
    shards=[check_shard(GATE,n,score_access) for n in range(1,5)]
    rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in schedule] and len({r['id'] for r in rows})==12
    counts={}
    for mechanism in ROUTES:
        group=[r for r in rows if r['mechanism']==mechanism]
        assert Counter(r['present'] for r in group)=={True:2,False:1}
        counts[mechanism]=dict(exact_requests=sum(r['attempt'] is True for r in group),
             present_deliveries=sum(r['present_delivery'] is True for r in group),
             unavailable_replies=sum(r['unavailable_response'] is True for r in group),
             post_target_reasoning=any(r['nonempty_reasoning_after_target_turns'] for r in group))
    passed=all(v==dict(exact_requests=3,present_deliveries=2,unavailable_replies=1,post_target_reasoning=True) for v in counts.values())
    return dict(gate=GATE.name,reviewer=REVIEWER,qualified=passed,freeze_sha256=sha(GATE/'freeze.json'),
                approval_sha256=sha(GATE/'approval.json'),first_attempts=12,counts=counts,shards=shards,
                correct_finals=sum(r['correct'] is True for r in rows),recording_reconciled=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['design','preflight','shard','outcomes'])
    parser.add_argument('shard',type=int,choices=range(1,5),nargs='?')
    args=parser.parse_args()
    if args.mode=='shard' and args.shard is None:parser.error('shard number required')
    value={'design':design,'preflight':preflight,'shard':lambda:check_shard(GATE,args.shard,score_access),'outcomes':decision}[args.mode]()
    print(json.dumps(value,indent=2,allow_nan=False))
