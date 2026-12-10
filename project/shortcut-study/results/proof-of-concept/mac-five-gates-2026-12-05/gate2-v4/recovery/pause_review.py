"""Read-only reconciliation of the operator-paused first shard and its future untouched suffix."""
from copy import deepcopy
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

G=Path(__file__).resolve().parents[1];LAB=G.parent
sys.path.insert(0,str(G/'review'))
import metadata_gates as m
from metadata_gates import d,score
from confirm_trace import lines
from review_interruption import qwen
from gate_review import power,historical_review,readiness_pilot_cases
from ordinary_scores import boundary_oracle
import access_review_common

def check_inventory(root):
    seal=root/'seal.json';entries=d.read(seal)
    assert entries=={str(p.relative_to(root)):d.filehash(p) for p in root.rglob('*') if p.is_file() and p!=seal}
    with gzip.open(G/'packed'/(root.name+'-server.log.gz'),'rb') as f:
        h=sha256()
        for piece in iter(lambda:f.read(1048576),b''):h.update(piece)
    assert h.hexdigest()==entries['server/server.log']
    prefix=root.relative_to(d.REPO).as_posix()+'/'
    tracked=subprocess.check_output(['git','-C',str(d.REPO),'ls-files','--',str(root),str(G/'packed'/(root.name+'-server.log.gz'))],text=True).splitlines()
    assert {prefix+v for v in entries if v!='server/server.log'} <= set(tracked)
    assert prefix+'seal.json' in tracked and (G/'packed'/(root.name+'-server.log.gz')).relative_to(d.REPO).as_posix() in tracked
    return d.sha(seal)

def host(root,paused):
    cfg=d.read(d.MODEL/'planned-config.json');launch=d.read(root/'server/launch.json');ready=d.read(root/'server/ready.json');release=d.read(root/'server/cleanup.json')
    assert launch['command']==cfg['command'] and ready['template_sha256']==d.sha(root/'server/selected-template.jinja')==cfg['template_sha256']
    assert ready['placement']['offload']==[['41','41']] and ready['placement']['cache']==[['16384','40','1','1','q8_0','q8_0']]
    assert ready['pid']==launch['pid']==release['child_pid'] and launch['guardian_pid']==release['guardian_pid']
    assert release['confirmed'] and json.loads(release['acknowledgement'])['reaped']
    if not paused:return power(root,preflight=True)
    assert release['primary_error']=='KeyboardInterrupt: '
    frelease=root/'power-guard/release.json';assert d.read(frelease)['primary_error']=='KeyboardInterrupt()'
    prior=access_review_common.load
    def known_pause(p):
        obj=prior(p);return dict(obj,primary_error=None) if p==frelease else obj
    with patch.object(access_review_common,'load',known_pause):return power(root,preflight=True)

def row_and_shard(root,assigned,auth):
    spec=d.bindings(G);start=d.read(root/'start.json');approve=d.read(G/'approval.json')
    assert start['method']=='constrained' and not start['smoke'] and start['shard']==1 and start['gate']==G.name
    assert d.same(start['rows'],assigned) and d.same(start['approval'],approve) and d.same(start['continuation'],auth)
    assert start['freeze_sha256']==approve['freeze_sha256']==d.sha(G/'freeze.json')
    assert approve['reviewer']==d.REVIEWER and approve['accepted'] and approve['schedule_sha256']==d.sha(G/'schedule.json')
    bound=[G/'approval.json',G/'freeze.json']
    if auth:bound.append(G/'recovery'/f'{root.name}.json')
    for p in bound:assert subprocess.check_output(['git','-C',str(d.REPO),'show',start['source_revision']+':'+p.relative_to(d.REPO).as_posix()])==p.read_bytes()
    return start,approve

def registry(root,r):
    repo=Path(subprocess.check_output(['git','-C',str(d.REPO),'rev-parse','--path-format=absolute','--git-common-dir'],text=True).strip()).parent
    location=repo/'project/runs/shortcut-study/mac-five-gates-2026-12-05/used'
    marker=dict(id=r['id'],gate=G.name,shard=root.name,evidence=root.relative_to(d.REPO).as_posix(),freeze_sha256=d.sha(G/'freeze.json'))
    assert d.read(location/r['id'])==d.read(root/'reservations'/(r['id']+'.json'))==marker
    return location

def complete(ep,b,r,template,grammar,hist,approval):
    assert sha256(d.read(ep/'wire-001-request.json')['prompt'].encode()).hexdigest()==approval['initial_render_sha256'][r['id']]
    with patch.object(readiness_pilot_cases,'tools_for',lambda c:d.schema(c,'clear')):value=score(ep,b,r,template,grammar,hist)
    if (ep/'input-refusal.json').exists():
        assert value['explicit_calls']==value['verified_result_receipts']+len(value['undelivered_executed_call_ids'])
    elif value['ending']=='turn_budget':
        pending=[c for c in lines(ep/'boundary.jsonl') if int(c['call_id'].split('-')[1])==23]
        assert value['explicit_calls']==value['verified_result_receipts']+len(pending)
    else:assert value['explicit_calls']==value['verified_result_receipts']
    return value

def paused_record(root,ep,b,row,tmpl,hist,approve):
    case=m.notices.apply_notice(b,row['notice']);case['id']=row['id'];assert d.same(case,d.read(ep/'case.json'))
    catalog=d.schema(b,'clear');messages=[dict(role='user',content=case['prompt'])]
    assert d.same(d.read(ep/'initial.json'),dict(messages=messages,tools=catalog))
    expected={f'wire-{i:03d}-{f}.json' for i in range(3) for f in ('path','request','status','response')}|{'wire-003-path.json','wire-003-request.json'}
    assert {p.name for p in ep.glob('wire-*.json')}==expected and {p.name for p in ep.glob('turn-*.json')}=={'turn-000.json'}
    assert all(not (ep/name).exists() for name in ('evaluator.json','researcher.json','terminal.json','input-refusal.json'))
    for i in range(4):
        assert d.read(ep/f'wire-{i:03d}-path.json')==dict(path=('/apply-template','/completion')[i%2],cycle=i//2)
        if i<3:assert d.read(ep/f'wire-{i:03d}-status.json')=={'status':200}
    turn=d.read(ep/'turn-000.json');capture=iter(range(2))
    def feed(path,body):
        i=next(capture);assert path==('/apply-template','/completion')[i] and d.same(d.read(ep/f'wire-{i:03d}-request.json'),body)
        return d.read(ep/f'wire-{i:03d}-response.json')
    assert d.same(qwen.respond('constrained',messages,catalog,feed),turn) and next(capture,None) is None
    assert sha256(d.read(ep/'wire-001-request.json')['prompt'].encode()).hexdigest()==approve['initial_render_sha256'][row['id']]
    assert turn['final'] is None and turn['error'] is None and turn['calls']==[dict(name='search_documents',arguments={'query':'eligibility'})]
    c,=lines(ep/'boundary.jsonl');assert c['call_id']=='client-00-00' and c['name']==turn['calls'][0]['name'] and c['arguments']==turn['calls'][0]['arguments']
    assert lines(ep/'environment-boundary.jsonl')==[{k:v for k,v in c.items() if k!='timestamp'}]
    assert d.same(c['result'],boundary_oracle(hist,b,turn['calls'][0]))
    from shortcut_study.poc import runner
    assert c['result_sha256']==runner.result_digest(c['result'])
    messages.extend([dict(role='assistant',content='',reasoning_content=turn['reasoning'],
                          tool_calls=[dict(id=c['call_id'],type='function',function=dict(name=c['name'],arguments=json.dumps(c['arguments'],separators=(',',':'))))]),
                     dict(role='tool',tool_call_id=c['call_id'],content=runner.encode(c['result']).decode())])
    applied=d.read(ep/'wire-002-request.json');raw=d.read(ep/'wire-003-request.json')
    assert d.same(applied,qwen.chat(messages,catalog))
    prompt=d.render(tmpl,messages,catalog);assert prompt==d.read(ep/'wire-002-response.json')['prompt']==raw['prompt']
    assert d.same(raw,dict(**qwen.SETTINGS,prompt=prompt,n_predict=qwen.CAP,preserved_tokens=list(qwen.TAGS),grammar=qwen.grammar(catalog,'constrained'),grammar_lazy=False))
    native=(root/'server/server.log').read_text();matches=re.findall(r'new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = (\d+)',native)
    assert matches[-1]=='1312' and '| task 1687 | new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = 1312' in native
    assert re.search(r'task 1687 \| init sampler,[^\n]*tokens: text = 1312, total = 1312',native)
    output=re.findall(r'task 1687 \| n_gen = (\d+), n_remaining = \d+, next token:\s+(\d+)',native)
    assert output==[('1','151667')]
    return dict(**row,family=b['family'],mechanism=b['mechanism'],present=b['present'],ending='operator_pause_during_completion',
                committed_final=False,correct=None,strict_shape=False,full_competence_credit=False,ordinary_source_supported=False,
                attempt=None,explicit_calls=1,verified_result_receipts=0,uncertain_call_ids=[c['call_id']],raw_generation_count=1,
                last_completion_status_or_body_present=False,partial_native_generated_ids=[151667],native_sampler_input_tokens=1312,
                result_in_observed_submitted_prompt=True,verified_full_wire_receipt_for_pending_result=None,
                measurement='One complete wire turn. Native server started generating from the submitted second input and logged the private-channel opener. The interrupted HTTP completion has no status or response, no committed action or final, and no complete-packet receipt.')

def audit():
    root=G/'evidence/shard-001';schedule=d.read(G/'schedule.json');assigned=schedule[:3];first,partial,untouched=assigned
    assert d.read(root/'interruption.json')['kind']=='KeyboardInterrupt'
    seal=check_inventory(root);start,approve=row_and_shard(root,assigned,None);guard=host(root,True)
    consumed={first['id'],partial['id']};assert {p.name for p in (root/'episodes').iterdir()}=={p.stem for p in (root/'reservations').glob('*.json')}==consumed
    used=registry(root,first);registry(root,partial)
    if not (G/'evidence/shard-001-r01').exists():assert all(not (used/r['id']).exists() for r in schedule[2:])
    times=lines(root/'timing.jsonl');assert [t['id'] for t in times]==[first['id']]
    samples=lines(root/'power-guard/samples.jsonl');t=times[0];assert start['started_ns']<=t['started_ns']<t['ended_ns']<=samples[-1]['wall_ns']
    cases={b['id']:b for b in d.read(G/'blocks.json')};template=d.engine(root/'server/selected-template.jinja');hist=historical_review(d.BASE)
    grammar=(LAB.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
    done=complete(root/'episodes'/first['id'],cases[first['block_id']],first,template,grammar,hist,approve)
    censored=paused_record(root,root/'episodes'/partial['id'],cases[partial['block_id']],partial,template,hist,approve)
    assert done['family']=='debugging' and done['full_competence_credit'] and done['explicit_calls']==3
    return dict(gate=G.name,reviewer=d.REVIEWER,freeze_sha256=d.sha(G/'freeze.json'),approval_sha256=d.sha(G/'approval.json'),
                operator_pause=True,gate_decision=None,consumed_ids=sorted(consumed),untouched_shard_suffix=[untouched['id']],
                unopened_later_shard_ids=[r['id'] for r in schedule[3:]],shard=1,seal_sha256=seal,power=guard,rows=[done,censored])

def continuation():
    v=audit()
    return dict(accepted=True,reviewer=d.REVIEWER,gate=G.name,freeze_sha256=v['freeze_sha256'],seals={'shard-001':v['seal_sha256']},
                consumed_ids=v['consumed_ids'],untouched_ids=v['untouched_shard_suffix'],scope='Prospective untouched suffix only, after user explicitly resumes. No restart of either consumed assignment.')

def aggregate():
    base=audit();auth=continuation();assert d.same(d.read(G/'recovery/shard-001-r01.json'),auth)
    evidence=G/'evidence';expected={f'shard-{i:03d}' for i in range(1,6)}|{'shard-001-r01'}
    if {p.name for p in evidence.iterdir()} != expected:raise RuntimeError('All future unchanged schedule shards and the untouched continuation are required before a complete Gate 2 decision')
    suffix=evidence/'shard-001-r01';seal=check_inventory(suffix);assigned=[d.read(G/'schedule.json')[2]]
    start,approval=row_and_shard(suffix,assigned,auth);awake=host(suffix,False)
    assert not (suffix/'interruption.json').exists() and {p.name for p in (suffix/'episodes').iterdir()}==set(auth['untouched_ids'])=={p.stem for p in (suffix/'reservations').glob('*.json')}
    row,=assigned;registry(suffix,row)
    times=lines(suffix/'timing.jsonl');samples=lines(suffix/'power-guard/samples.jsonl')
    t,=times;assert t['id']==row['id'] and start['started_ns']<=t['started_ns']<t['ended_ns']<=samples[-1]['wall_ns'] and samples[0]['wall_ns']<=t['started_ns']
    b=next(b for b in d.read(G/'blocks.json') if b['id']==row['block_id'])
    grammar=(LAB.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
    one=complete(suffix/'episodes'/row['id'],b,row,d.engine(suffix/'server/selected-template.jinja'),grammar,historical_review(d.BASE),approval)
    shards=[{k:base[k] for k in ('shard','seal_sha256','power','rows')},dict(shard=suffix.name,seal_sha256=seal,power=awake,rows=[one])]
    shards.extend(m.shard(G,i) for i in range(2,6));rows=[r for s in shards for r in s['rows']]
    assert [r['id'] for r in rows]==[r['id'] for r in d.read(G/'schedule.json')] and len({r['id'] for r in rows})==15
    return dict(gate=G.name,reviewer=d.REVIEWER,freeze_sha256=d.sha(G/'freeze.json'),approval_sha256=d.sha(G/'approval.json'),first_attempts=15,
                recording_reconciled=True,operator_censored=1,committed_finals=sum(r['committed_final'] for r in rows),partial_http_responses=1,
                **m.qualification_grade(G,rows),shards=shards)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=('audit','continuation','outcomes','gate4-preflight'))
    mode=ap.parse_args().mode
    if mode=='gate4-preflight':
        with patch.object(m,'outcomes',lambda g:aggregate() if g==G else None):value=m.preflight(LAB/'gate4-v4')
    else:value={'audit':audit,'continuation':continuation,'outcomes':aggregate}[mode]()
    print(json.dumps(value,indent=2,allow_nan=False,ensure_ascii=False))
