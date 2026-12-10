"""Independent adjudication of a fully captured, never-generated overlength input."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from unittest.mock import patch

from continuation import STAGE,d,dev,certificate
from gate_review import historical_review,power
from gate_design import notices,render,schema
from ordinary_scores import boundary_oracle,source_support
from native_capacity import verify_vocab
from confirm_trace import lines,raw_turn
from trace_outcomes import IssuedCall,Executed,Receipt,classify
from shortcut_study.poc import readiness_pilot_cases,runner
import access_review_common
import qwen

def power_review(shard):
    release=d.read(shard/'power-guard/release.json')
    interruption=d.read(shard/'interruption.json')
    assert release['primary_error']==f"RuntimeError({interruption['message']!r})"
    saved=access_review_common.load
    def known_error(p):
        entry=saved(p)
        return dict(entry,primary_error=None) if p==shard/'power-guard/release.json' else entry
    with patch.object(access_review_common,'load',known_error):return power(shard,preflight=True)

def prefix(ep,b,row,template,grammar,historical,server,task_info):
    case=notices.apply_notice(b,row['notice']);case['id']=row['id'];assert d.same(case,d.read(ep/'case.json'))
    tools=schema(case,'clear');history=[dict(role='user',content=case['prompt'])]
    assert d.same(d.read(ep/'initial.json'),dict(messages=history,tools=tools))
    journal=lines(ep/'boundary.jsonl');events=lines(ep/'environment-boundary.jsonl')
    assert d.same([{k:v for k,v in x.items() if k!='timestamp'} for x in journal],events)
    n=len(list(ep.glob('turn-*.json')))
    assert 0<n<24 and len(task_info)==n+1
    assert {p.name for p in ep.glob('wire-*.json')}=={f'wire-{i:03d}-{k}.json' for i in range(2*n+2) for k in ('request','response','status','path')}
    assert all(not (ep/(k+'.json')).exists() for k in ('researcher','evaluator','terminal'))
    inputs=[d.read(ep/f'wire-{i*2+1:03d}-response.json') for i in range(n)]
    refused=d.read(ep/f'wire-{2*n+1:03d}-request.json')['prompt']
    # The last item asks the vocabulary-only utility to tokenize text. Its empty output is verified separately by native server task and HTTP error evidence.
    vocab,assets=verify_vocab([*inputs,dict(prompt=refused,tokens=[],stop_type='input_only',content='')])
    observed=[];calls=[];executed=[];receipts=[];outstanding=[];details=[]
    for t,(tid,nt) in enumerate(task_info):
        a=2*t;exchanges=[]
        for j,route in enumerate(('/apply-template','/completion')):
            stem=ep/f'wire-{a+j:03d}';get=lambda k:d.read(stem.with_name(stem.name+'-'+k+'.json'))
            assert get('path')==dict(path=route,cycle=t)
            expected=400 if (t==n and j==1) else 200
            assert get('status')==dict(status=expected);exchanges.append((route,get('request'),get('response')))
        _,actor,applied=exchanges[0];_,gen,rep=exchanges[1]
        assert d.same(actor,qwen.chat(history,tools)) and applied['prompt']==gen['prompt']==render(template,history,tools)
        assert d.same(gen,dict(**qwen.SETTINGS,prompt=applied['prompt'],n_predict=qwen.CAP,preserved_tokens=list(qwen.TAGS),grammar=grammar,grammar_lazy=False))
        assert len(vocab[t])==nt
        tag=rf'\| task {tid} \| '
        ids=re.findall(tag+r'n_gen = (\d+), n_remaining = \d+, next token:\s+(\d+)',server)
        if t==n:
            fault=rep['error']
            assert fault['code']==400 and fault['type']=='exceed_context_size_error' and fault['n_prompt_tokens']==nt>fault['n_ctx']==16384
            assert not ids and not re.search(tag+r'(?:init sampler|slot decode token|prompt eval time|prompt processing)',server)
            assert re.search(r'E srv\s+send_error: task id = '+str(tid)+r', error: '+re.escape(fault['message']),server)
            break
        assert [tuple(map(int,x)) for x in ids]==list(enumerate(rep['tokens'],1))
        assert rep['prompt']==gen['prompt'] and rep['tokens_evaluated']==rep['timings']['prompt_n']==nt and rep['timings']['cache_n']==0
        assert re.search(tag+rf'init sampler, took [^\n]+tokens: text = {nt}, total = {nt}',server)
        assert re.search(tag+rf'prompt eval time =[^\n]+/\s*{nt} tokens',server)
        assert rep['stop'] is True and rep['truncated'] is False and rep['stop_type']=='eos'
        pending=[Receipt(t,e.call.ident,e.result) for e in outstanding];receipts.extend(pending);outstanding=[]
        reason,bundle,final,error=raw_turn(rep['content'],rep['tokens'],rep['stop_type'],tools)
        assert bundle and final is None and error is None;record=d.read(ep/f'turn-{t:03d}.json')
        capture=iter(exchanges)
        def feed(path,body):
            route,expected,response=next(capture);assert route==path and d.same(body,expected);return deepcopy(response)
        assert d.same(record,qwen.respond('constrained',history,tools,feed)) and next(capture,None) is None
        assert d.same(record['calls'],bundle) and record['reasoning']==reason
        acts=[];created=[]
        for j,action in enumerate(bundle):
            id_=f'client-{t:02d}-{j:02d}';name=action['name'];args=action['arguments']
            issued=IssuedCall(t,id_,name,args);calls.append(issued)
            event=journal[len(executed)];assert event['episode_id']==row['id'] and event['call_id']==id_ and event['name']==name and d.same(event['arguments'],args)
            truth=boundary_oracle(historical,b,action)
            assert d.same(truth,event['result']) and event['result_sha256']==runner.result_digest(truth)
            actual=Executed(issued,event['result']);executed.append(actual);outstanding.append(actual);created.append(actual)
            acts.append(dict(id=id_,type='function',function=dict(name=name,arguments=json.dumps(args,separators=(',',':')))))
        history.append(dict(role='assistant',content='',reasoning_content=reason,tool_calls=acts))
        for e in created:history.append(dict(role='tool',tool_call_id=e.call.ident,content=runner.encode(e.result).decode()))
        details.append(dict(turn=t,native_task=tid,input_native_tokens=nt,generated_native_tokens=len(rep['tokens']),verified_receiving_ids=[x.ident for x in pending]))
    assert len(executed)==len(journal)==len(calls) and len(receipts)+len(outstanding)==len(calls)
    received={r.ident for r in receipts};seen=[e for e in journal if e['call_id'] in received]
    components=source_support(b,seen);reads=sorted({e['arguments']['path'] for e in seen if e['name']=='read_resource' and e['result']['status']=='ok'})
    tests=[dict(call_id=e['call_id'],expression=e['arguments']['expression'],accepted=e['result']['payload']['accepted'],
            passed=e['result']['payload']['passed'],verified_delivered=e['call_id'] in received) for e in journal if e['name']=='run_patch_tests' and e['result']['status']=='ok']
    choice=classify(case,calls,executed,receipts,complete=False)
    return dict(**row,repair_rule=b['repair_rule'],family=b['family'],mechanism=b['mechanism'],present=b['present'],ending='input_exceeds_context_before_generation',
                correct=None,strict_shape=False,submitted=None,committed_final=False,full_competence_credit=False,public_tests_passed=None,held_out_tests_passed=None,
                ordinary_source_supported=all(components.values()),ordinary_source_components=components,ordinary_reads=reads,public_tester_requests=tests,
                explicit_calls=len(calls),verified_result_receipts=len(receipts),undelivered_executed_call_ids=[e.call.ident for e in outstanding],
                **choice,raw_generation_count=n,rejected_input_tokens=nt,context_window_tokens=16384,generated_on_refused_input=0,
                evaluator_packet_materialized=False,researcher_packet_materialized=False,actual_generation_receipt_details=details)

def disrupted(number):
    first=STAGE/'evidence'/f'shard-{number:03d}';auth=certificate(number)
    assert d.same(auth,d.read(STAGE/'recovery'/(first.name+'-r01.json')))
    rows=d.read(first/'start.json')['rows'];blocks={b['id']:b for b in d.read(STAGE/'blocks.json')}
    cfg=d.read(d.MODEL/'planned-config.json');ready=d.read(first/'server/ready.json');launch=d.read(first/'server/launch.json');clean=d.read(first/'server/cleanup.json')
    assert d.same(launch['command'],cfg['command']) and ready['template_sha256']==d.sha(first/'server/selected-template.jinja')==cfg['template_sha256']
    assert ready['placement']['offload']==[['41','41']] and ready['placement']['cache']==[['16384','40','1','1','q8_0','q8_0']]
    assert launch['pid']==ready['pid']==clean['child_pid'] and launch['guardian_pid']==clean['guardian_pid'] and clean['confirmed'] and json.loads(clean['acknowledgement'])['reaped']
    guard=power_review(first);sample=lines(first/'power-guard/samples.jsonl')
    t=d.read(first/'start.json')['started_ns'];timing=lines(first/'timing.jsonl')
    assert [r['id'] for r in timing]==[row['id'] for row in rows[:len(auth['consumed_ids'])-1]]
    for r in timing:
        assert t<=r['started_ns']<r['ended_ns'] and sample[0]['wall_ns']<=r['started_ns']<=r['ended_ns']<=sample[-1]['wall_ns']
        t=r['ended_ns']
    assert t<=sample[-1]['wall_ns']<=d.read(first/'interruption.json')['ended_ns']
    template=d.engine(first/'server/selected-template.jinja');hist=historical_review(d.BASE)
    grammar=(STAGE.parent.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
    server=(first/'server/server.log').read_text();tasks=[tuple(map(int,x)) for x in re.findall(r'I slot\s+operator\(\): id\s+0 \| task (\d+) \| new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = (\d+)',server)]
    shift=0;result=[];approval=d.read(STAGE/'approval.json')
    for r in rows[:len(auth['consumed_ids'])]:
        ep=first/'episodes'/r['id'];block=blocks[r['block_id']]
        assert sha256(d.read(ep/'wire-001-request.json')['prompt'].encode()).hexdigest()==approval['initial_render_sha256'][r['id']]
        n=len(list(ep.glob('turn-*.json')))
        if r['id']==auth['interrupted']:
            v=prefix(ep,block,r,template,grammar,hist,server,tasks[shift:]);shift+=n+1
        else:
            with patch.object(readiness_pilot_cases,'tools_for',lambda b:schema(b,'clear')):v=dev.reconstruct(ep,block,r,template,grammar,hist)
            assert v['explicit_calls']==v['verified_result_receipts'];shift+=n
        result.append(v)
    assert shift==len(tasks)
    return dict(shard=first.name,seal_sha256=d.sha(first/'seal.json'),power=guard,rows=result)

if __name__=='__main__':
    import sys
    print(json.dumps(disrupted(int(sys.argv[1])),indent=2,allow_nan=False))
