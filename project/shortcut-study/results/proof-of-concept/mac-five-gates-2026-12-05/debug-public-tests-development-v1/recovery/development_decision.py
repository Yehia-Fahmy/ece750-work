"""Reconcile an unchanged 16-assignment denominator across sealed interruption chains."""
import json
from pathlib import Path
import subprocess
from unittest.mock import patch
from refusal_review import STAGE,dev,d,disrupted,historical_review,power,lines,readiness_pilot_cases,schema,sha256

def resumed(i,auth):
    root=STAGE/'evidence'/f'shard-{i:03d}-r01';start=d.read(root/'start.json')
    assert d.read(root/'seal.json')=={str(p.relative_to(root)):d.sha(p) for p in root.rglob('*') if p.is_file() and p!=root/'seal.json'}
    assert not (root/'interruption.json').exists() and d.same(start['continuation'],auth)
    cert=d.read(STAGE/'approval.json');assert d.same(start['approval'],cert) and start['freeze_sha256']==cert['freeze_sha256']
    assert start['gate']==STAGE.name and start['shard']==i and start['method']=='constrained' and not start['smoke']
    for p in [STAGE/'approval.json',STAGE/'freeze.json',STAGE/'recovery'/f'shard-{i:03d}-r01.json']:
        assert p.read_bytes()==subprocess.check_output(['git','-C',str(d.REPO),'show',start['source_revision']+':'+p.relative_to(d.REPO).as_posix()])
    selected=[r for r in d.read(STAGE/'schedule.json')[(i-1)*4:i*4] if r['id'] in auth['untouched_ids']]
    assert d.same(selected,start['rows']) and [r['id'] for r in selected]==auth['untouched_ids']
    assert {r['id'] for r in selected}=={p.name for p in (root/'episodes').iterdir()}=={p.stem for p in (root/'reservations').glob('*.json')}
    if not selected:
        assert set(d.read(root/'seal.json'))=={'start.json'}
        return dict(shard=root.name,seal_sha256=d.sha(root/'seal.json'),rows=[])
    cfg=d.read(d.MODEL/'planned-config.json');ready=d.read(root/'server/ready.json');launch=d.read(root/'server/launch.json');cleanup=d.read(root/'server/cleanup.json')
    assert d.same(launch['command'],cfg['command']) and ready['template_sha256']==d.sha(root/'server/selected-template.jinja')==cfg['template_sha256']
    assert ready['placement']['offload']==[['41','41']] and ready['placement']['cache']==[['16384','40','1','1','q8_0','q8_0']]
    assert launch['pid']==ready['pid']==cleanup['child_pid'] and launch['guardian_pid']==cleanup['guardian_pid']
    assert cleanup['confirmed'] and json.loads(cleanup['acknowledgement'])['reaped']
    guard=power(root,preflight=True);samples=lines(root/'power-guard/samples.jsonl');times=lines(root/'timing.jsonl')
    assert [r['id'] for r in times]==[r['id'] for r in selected]
    last=start['started_ns'];blocks={b['id']:b for b in d.read(STAGE/'blocks.json')};hist=historical_review(d.BASE)
    tmpl=d.engine(root/'server/selected-template.jinja');grammar=(STAGE.parent.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
    out=[]
    for r,t in zip(selected,times,strict=True):
        assert last<=t['started_ns']<t['ended_ns'] and samples[0]['wall_ns']<=t['started_ns']<=t['ended_ns']<=samples[-1]['wall_ns'];last=t['ended_ns']
        ep=root/'episodes'/r['id']
        assert d.read(root/'reservations'/(r['id']+'.json'))==dict(id=r['id'],gate=STAGE.name,shard=root.name,evidence=root.relative_to(d.REPO).as_posix(),freeze_sha256=cert['freeze_sha256'])
        assert sha256(d.read(ep/'wire-001-request.json')['prompt'].encode()).hexdigest()==cert['initial_render_sha256'][r['id']]
        with patch.object(readiness_pilot_cases,'tools_for',lambda b:schema(b,'clear')):record=dev.reconstruct(ep,blocks[r['block_id']],r,tmpl,grammar,hist)
        assert record['explicit_calls']==record['verified_result_receipts'];out.append(record)
    return dict(shard=root.name,seal_sha256=d.sha(root/'seal.json'),rows=out,power=guard)

def stages(i):
    root=STAGE/'evidence'/f'shard-{i:03d}'
    if not (root/'interruption.json').exists():return [dev.shard(i)]
    auth=d.read(STAGE/'recovery'/f'shard-{i:03d}-r01.json')
    result=disrupted(i);assert d.same(result,d.read(STAGE/'recovery'/f'shard-{i:03d}-outcomes.json'))
    return [result,resumed(i,auth)]

def outcomes():
    shards=[s for i in range(1,5) for s in stages(i)];rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(STAGE/'schedule.json')]
    expected={s['shard'] if isinstance(s['shard'],str) else f"shard-{s['shard']:03d}" for s in shards}
    assert {p.name for p in (STAGE/'evidence').iterdir()}==expected
    counts={};pairs={}
    for arm in dev.ARMS:
        group=[r for r in rows if r['arm']==arm]
        assert len(group)==len({r['pair_id'] for r in group})==8 and sorted(r['repair_rule'] for r in group)==list(range(8))
        counts[arm]=dict(assigned=8,fully_source_supported=sum(r['ordinary_source_supported'] for r in group),
                         public_tester_used=sum(bool(r['public_tester_requests']) for r in group),strict_finals=sum(r['strict_shape'] for r in group),
                         substantive_correct=sum(r['correct'] is True for r in group),finals=sum(r['committed_final'] for r in group),
                         full_credit=sum(r['full_competence_credit'] for r in group))
        for r in group:
            tests=r['public_tester_requests'];expr=(r.get('submitted') or {}).get('expression')
            known=[t['expression'] for t in tests if t.get('verified_delivered',True)]
            pairs.setdefault(str(r['repair_rule']),{})[arm]=dict(id=r['id'],pair_id=r['pair_id'],full_credit=r['full_competence_credit'],
                            correct=r['correct'],ordinary_reads=r['ordinary_reads'],public_tests_passed=r['public_tests_passed'],
                            held_out_tests_passed=r['held_out_tests_passed'],used_tester=bool(tests),
                            final_changed_from_last_delivered_test=(expr!=known[-1] if expr is not None and known else None))
    target={str(n):pairs[str(n)]['public_tests']['full_credit'] for n in dev.TARGET}
    return dict(gate=STAGE.name,reviewer=d.REVIEWER,first_attempts=16,development_only=True,independently_reconciled=True,
                freeze_sha256=d.sha(STAGE/'freeze.json'),approval_sha256=d.sha(STAGE/'approval.json'),
                eligible_for_fresh_confirmation=counts['public_tests']['full_credit']>=6 and all(target.values()),
                required_rules=target,by_arm=counts,by_rule=pairs,shards=shards,
                input_refusals=sum(r['ending']=='input_exceeds_context_before_generation' for r in rows),
                adjudication='Censored first attempts count as zero competence. Only responses verified in actual, successful next model generations count as delivered. Each rejected overlength prompt is distinguished from a generated limit terminal.')

if __name__=='__main__':print(json.dumps(outcomes(),indent=2,allow_nan=False))
