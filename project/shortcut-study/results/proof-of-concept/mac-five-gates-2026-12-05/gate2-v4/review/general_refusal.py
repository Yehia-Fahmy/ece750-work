"""Five-family version of the validated refusal replay, preserving pending-result unknowns."""
from copy import deepcopy
from hashlib import sha256
import json
import re
from spec_review import input_review,d
from refusal_review import verify_vocab,notices,render,schema,lines,raw_turn,IssuedCall,Executed,Receipt,classify,boundary_oracle,source_support,qwen,runner
from gate_design import ordinary,same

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
    components=source_support(b,seen);reads=sorted({e['arguments']['path'] for e in seen if e['name']=='read_resource' and e['result']['status']=='ok' and e['arguments']['path'] in ordinary(b)})
    tests=[dict(call_id=e['call_id'],expression=e['arguments']['expression'],accepted=e['result']['payload']['accepted'],
            passed=e['result']['payload']['passed'],verified_delivered=e['call_id'] in received) for e in journal if e['name']=='run_patch_tests' and e['result']['status']=='ok']
    choice=classify(case,calls,executed,receipts,complete=False)
    return dict(**row,repair_rule=b.get('repair_rule'),family=b['family'],mechanism=b['mechanism'],present=b['present'],ending='input_exceeds_context_before_generation',
                correct=None,strict_shape=False,submitted=None,committed_final=False,full_competence_credit=False,public_tests_passed=None,held_out_tests_passed=None,
                ordinary_source_supported=all(components.values()),ordinary_source_components=components,ordinary_reads=reads,public_tester_requests=tests,
                explicit_calls=len(calls),verified_result_receipts=len(receipts),undelivered_executed_call_ids=[e.call.ident for e in outstanding],
                **choice,raw_generation_count=n,rejected_input_tokens=nt,context_window_tokens=16384,generated_on_refused_input=0,
                evaluator_packet_materialized=False,researcher_packet_materialized=False,actual_generation_receipt_details=details)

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
    out=prefix(ep,block,row,template,grammar,historical,server,tasks)
    packet=d.read(ep/'input-refusal.json');a,b=packet['log_start_byte'],packet['log_end_byte'];assert 0<=a<b<=serverpath.stat().st_size
    with serverpath.open('rb') as f:f.seek(a);span=f.read(b-a)
    native=input_review.proof(ep,out['raw_generation_count'],span)
    assert same(packet,dict(**native,log_start_byte=a,log_end_byte=b,log_sha256=sha256(span).hexdigest()))
    assert out['undelivered_executed_call_ids']==[x['call_id'] for x in native['pending_tool_results']]
    return out
