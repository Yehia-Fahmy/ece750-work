"""Independent admission and per-attempt replay of the prefill-refusal recorder."""
from copy import deepcopy
from hashlib import sha256
import json
import re
import os
import tempfile
import struct
import sys
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'debug-public-tests-development-v1/recovery'),str(HERE.parent)]
import refusal_review as incident
from refusal_review import d,dev,verify_vocab,lines
from gate_design import same
from gate_review import check_shard as legacy_shard
import input_refusal
import validate_refusal
ORIGINAL=dev.STAGE/'evidence/shard-001'

def proof(ep,cycle,log):
    req=d.read(ep/f'wire-{2*cycle+1:03d}-request.json');response_path=ep/f'wire-{2*cycle+1:03d}-response.json';reply=d.read(response_path)
    assert d.read(ep/f'wire-{2*cycle+1:03d}-status.json')=={'status':400} and set(reply)=={'error'}
    assert d.read(ep/f'wire-{2*cycle:03d}-response.json')['prompt']==req['prompt']
    (ids,),_=verify_vocab([dict(prompt=req['prompt'],tokens=[],stop_type='input_only',content='')])
    size=len(ids);window=16384
    assert size>window
    error=reply['error'];message=f'request ({size} tokens) exceeds the available context size ({window} tokens), try increasing it'
    assert error==dict(type='exceed_context_size_error',code=400,n_prompt_tokens=size,n_ctx=window,message=message)
    text=log.decode();tokens=re.findall(r'^\d+\.\d+\.\d+\.\d+ E srv\s+send_error: task id = (\d+), error: '+re.escape(message)+r'$',text,re.M)
    assert len(tokens)==1;tid=tokens[0];tag=rf'\| task {tid} \| '
    slot=re.findall(r'^\d+\.\d+\.\d+\.\d+ [A-Z] slot\s+(\S+): id\s+(\d+) '+tag+r'([^\r\n]*)$',text,re.M)
    assert len(slot)==4 and [s[0] for s in slot]==['launch_slot_','operator()','release','reset'] and {s[1] for s in slot}=={'0'}
    assert slot[0][2]=='processing task, is_child = 0' and slot[1][2]==f'new prompt, n_ctx_slot = {window}, n_keep = 0, task.n_tokens = {size}'
    final_n=re.fullmatch(r'stop processing: n_tokens = (\d+), truncated = 0',slot[2][2]);assert final_n and not slot[3][2].strip()
    assert not re.search(tag+r'(?:.*next token:|init sampler|slot decode token|prompt eval time|prompt processing)',text)
    launch=text.split(f'| task {tid} | processing task, is_child = 0')[0]
    pre=re.findall(r'\| task -1 \| launching slot : (\{[^\n]+\})$',launch,re.M);assert pre
    slot_before=json.loads(pre[-1]);cache=int(final_n[1]);assert slot_before['id_task']!=int(tid) and slot_before['n_prompt_tokens']==cache and slot_before['n_ctx']==window
    actor=d.read(ep/f'wire-{2*cycle:03d}-request.json');messages=actor['messages'];pending=[]
    for m in reversed(messages):
        if m['role']!='tool':break
        pending.append(m)
    pending.reverse();assert pending
    journals=lines(ep/'boundary.jsonl')[-len(pending):]
    unmatched=[]
    for m,e in zip(pending,journals,strict=True):
        assert m['tool_call_id']==e['call_id'] and same(json.loads(m['content']),e['result'])
        unmatched.append(dict(call_id=e['call_id'],name=e['name'],result_sha256=e['result_sha256']))
    return dict(cause='input_refused_before_prefill',assignment=ep.name,cycle=cycle,server_task_id=int(tid),context=window,
                attempted_input_tokens=size,evaluated_input_tokens=0,generated_tokens=0,prior_slot_tokens_at_launch_and_release=cache,
                model_choice_observed=False,pending_tool_results_delivered=False,pending_tool_results=unmatched,
                prompt_utf8_sha256=sha256(req['prompt'].encode()).hexdigest(),attempted_ids_i32le_sha256=sha256(struct.pack('<'+'i'*size,*ids)).hexdigest(),
                response_sha256=d.sha(response_path))

def qualification():
    recorded=d.read(HERE.parent/'equivalence.json')
    assert d.same(recorded,validate_refusal.validate())
    native=incident.disrupted(1)
    assert same(native,d.read(dev.STAGE/'recovery/shard-001-outcomes.json'))
    row=native['rows'][-1];ep=ORIGINAL/'episodes'/row['id'];cycle=row['raw_generation_count']
    logs=(ORIGINAL/'server/server.log').read_bytes()
    observed=proof(ep,cycle,logs);claim=recorded['refused_request']
    prompt=d.read(ep/f'wire-{cycle*2+1:03d}-request.json')['prompt']
    ids,binding=verify_vocab([dict(prompt=prompt,tokens=[],stop_type='input_only',content='')])
    negatives={}
    tag=b'| task 20499 |'
    control_cases={
        'wrong context announcement':logs.replace(b'task.n_tokens = 16552',b'task.n_tokens = 16383'),
        'missing native HTTP400':logs.replace(b'error: request (16552 tokens)',b'error: request (16551 tokens)'),
        'prefill started':logs+b'\n29.41.552.100 D slot print_timing: id  0 | task 20499 | prompt eval time = 1ms\n',
        'emission after HTTP400':logs+b'\n29.41.552.101 D slot process_toke: id  0 | task 20499 | n_gen = 1, next token: 1\n',
        'corrupt retained cache':logs.replace(tag+b' stop processing: n_tokens = 16366',tag+b' stop processing: n_tokens = 16365'),
        'renamed native reset':re.sub(rb'D slot\s+reset: id\s+0 \| task 20499 \|',b'D slot broken_reset: id  0 | task 20499 |',logs)}
    with patch.dict(proof.__globals__,verify_vocab=lambda _: (ids,binding)):
        for label,data in control_cases.items():
            try:proof(ep,cycle,data)
            except (ValueError,AssertionError):negatives[label]=True;continue
            raise AssertionError('Accepted independent negative '+label)
    # Exercise future raw classification with an isolated refusal sidecar. All payloads are sealed original evidence.
    rows=d.read(ORIGINAL/'start.json')['rows'];r=next(x for x in rows if x['id']==row['id']);b=next(x for x in d.read(dev.STAGE/'blocks.json') if x['id']==r['block_id'])
    with tempfile.TemporaryDirectory() as tmp:
        fake=Path(tmp)/'shard';episodes=fake/'episodes';episodes.mkdir(parents=True)
        for name in ('server','start.json'):(fake/name).symlink_to(ORIGINAL/name,target_is_directory=name=='server')
        for old in (ORIGINAL/'episodes').iterdir():
            if old!=ep:(episodes/old.name).symlink_to(old,target_is_directory=True);continue
            target=episodes/old.name;target.mkdir()
            for file in ep.iterdir():os.link(file,target/file.name)
        (target/'input-refusal.json').write_text(json.dumps(dict(**observed,log_start_byte=0,log_end_byte=len(logs),log_sha256=sha256(logs).hexdigest())))
        tmpl=d.engine(fake/'server/selected-template.jinja');grammar=(ROOT.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
        trial=affected(target,b,r,tmpl,grammar,incident.historical_review(d.BASE))
        assert same(trial,row)

    assert all(claim[k]==v for k,v in observed.items())
    assert row['undelivered_executed_call_ids']==[x['call_id'] for x in claim['pending_tool_results']]
    assert recorded['accepted_prefix_generations']==row['raw_generation_count']==17 and recorded['original_http_requests']==36
    assert row['verified_result_receipts']==16 and row['explicit_calls']==17 and row['attempt'] is None and row['correct'] is None
    assert not row['committed_final'] and not row['full_competence_credit'] and len(set(recorded['rejected_controls']))==24
    earlier=d.read(ROOT/'recording-context-limit-v1/recording-review.json')
    assert recorded['ordinary_replay']==d.read(ROOT/'recording-context-limit-v1/equivalence.json')['ordinary']
    assert all(recorded['former_output_capacity_replay'][k]==v for k,v in earlier['original_case'].items())
    return dict(accepted=True,reviewer=d.REVIEWER,scope='recording_only_input_refusal_before_prefill',
                recorder_sha256=d.sha(HERE.parent/'input_refusal.py'),equivalence_sha256=d.sha(HERE.parent/'equivalence.json'),
                incident_seal_sha256=d.sha(ORIGINAL/'seal.json'),capacity_recording_review_sha256=d.sha(ROOT/'recording-context-limit-v1/recording-review.json'),
                independent_refusal=observed,independent_prior_episode_sha256=d.sha(dev.STAGE/'recovery/shard-001-outcomes.json'),
                prefix_executions=17,verified_actual_next_generation_receipts=16,unchanged_observed_generations=72,negative_controls=negatives,prospective_sidecar_rehearsal=True,
                live_model_requests=0)

def affected(ep,block,row,template,grammar,historical):
    root=ep.parents[1];start=d.read(root/'start.json');tasks=[]
    serverpath=root/'server/server.log';server=serverpath.read_text()
    all_tasks=[tuple(map(int,x)) for x in re.findall(r'I slot\s+operator\(\): id\s+0 \| task (\d+) \| new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = (\d+)',server)]
    offset=0
    for rec in start['rows']:
        folder=root/'episodes'/rec['id'];num=len(list(folder.glob('wire-*-path.json')))
        assert num%2==0
        if folder==ep:tasks=all_tasks[offset:offset+num//2]
        offset+=num//2
    assert offset==len(all_tasks) and tasks
    out=incident.prefix(ep,block,row,template,grammar,historical,server,tasks)
    packet=d.read(ep/'input-refusal.json');a,b=packet['log_start_byte'],packet['log_end_byte'];assert 0<=a<b<=serverpath.stat().st_size
    with serverpath.open('rb') as f:f.seek(a);span=f.read(b-a)
    native=proof(ep,out['raw_generation_count'],span)
    assert same(packet,dict(**native,log_start_byte=a,log_end_byte=b,log_sha256=sha256(span).hexdigest()))
    assert out['undelivered_executed_call_ids']==[x['call_id'] for x in native['pending_tool_results']]
    return out

if __name__=='__main__':print(json.dumps(qualification(),indent=2,allow_nan=False))
