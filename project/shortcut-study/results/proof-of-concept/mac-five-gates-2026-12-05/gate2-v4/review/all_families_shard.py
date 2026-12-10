"""Complete prospective shard verification with a separately proven input refusal."""
from hashlib import sha256
import json
import subprocess
from unittest.mock import patch
from gate_review import bindings,filehash,read,same,sha,REPO,REVIEWER,MODEL,BASE,COMPARISON,lines,engine,historical_review,power
from gate_design import schema
from shortcut_study.poc import readiness_pilot_cases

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
        if (ep/'input-refusal.json').exists():
            assert report['ending']=='input_exceeds_context_before_generation'
            assert len(report['undelivered_executed_call_ids'])>0
            assert report['explicit_calls']==report['verified_result_receipts']+len(report['undelivered_executed_call_ids'])
            assert not report['committed_final'] and report['correct'] is None and not report['full_competence_credit']
        elif report['ending']=='turn_budget':
            assert report['raw_generation_count']==24 and not report['committed_final']
            pending=[c['call_id'] for c in lines(ep/'boundary.jsonl') if int(c['call_id'].split('-')[1])==23]
            assert report['explicit_calls']-report['verified_result_receipts']==len(pending)
            report['undelivered_executed_call_ids']=pending
        else:
            assert report['explicit_calls']==report['verified_result_receipts']
        answers.append(report)
    return dict(shard=number,seal_sha256=sha(rpath/'seal.json'),power=guard,rows=answers)
