"""Read-only disposition of an unhandled native end-of-generation token after private reasoning."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

STAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(STAGE))
import review_bridge as bridge
from native_replay import compare
from general_refusal import (verify_vocab,notices,render,schema,lines,raw_turn,IssuedCall,Executed,Receipt,
                            classify,boundary_oracle,source_support,qwen,runner)
from confirm_trace import CONTROL, EOS
from ordinary_scores import check_answer
from gate_design import ordinary

d=bridge.d
ALTERNATE=151643
FAILURE='EOS must occur only as the terminal token of an EOS response'


def require(condition,msg):
    if not condition:raise ValueError(msg)


def private_only(reply):
    ids=reply['tokens'];raw=reply['content']
    require(reply['stop'] is True and reply['stop_type']=='eos' and reply['truncated'] is False and reply['stopping_word']=='','not ordinary native EOG')
    require(ids and ids[-1]==ALTERNATE and ids.count(ALTERNATE)==1 and EOS not in ids,'unexpected or repeated end marker')
    require([v for v in ids if v in CONTROL.values()]==[CONTROL['<think>'],CONTROL['</think>']] and ids[0]==CONTROL['<think>'],'wrong control-token sequence')
    require(raw.startswith('<think>') and raw.count('<think>')==raw.count('</think>')==1,'missing or repeated reasoning boundary')
    reasoning,_,suffix=raw[len('<think>'):].partition('</think>')
    require(reasoning.strip() and not suffix.strip(),'public output, empty reasoning or public action after private boundary')
    require(not any(v in reasoning for v in (*CONTROL,'<|im_start|>','<|im_end|>','<|endoftext|>')),'control material in private channel')
    return reasoning


def exact_native(reply,tokenized,record):
    n=record['input_tokens'];tokens=reply['tokens']
    require(type(n) is int and n==len(tokenized)==reply['tokens_evaluated']==reply['timings']['prompt_n'] and reply['timings']['cache_n']==0,'incomplete native prefill')
    require(len(tokens)==record['generated_tokens']==reply['tokens_predicted']==reply['timings']['predicted_n'] and all(type(x) is int for x in tokens),'generated count or type mismatch')
    require(record['status']==200 and sha256(json.dumps(tokens,separators=(',',':')).encode()).hexdigest()==record['generated_ids_sha256'],'native sampled sequence mismatch')


def affected(ep,b,row,template,grammar,historical):
    root=ep.parents[1]
    msg=d.read(root/'interruption.json')
    require(msg['kind']=='RuntimeError' and msg['message']==FAILURE,'outside alternate-EOG recovery scope')
    n=len(list(ep.glob('turn-*.json')))
    require(0<=n<24 and {x.name for x in ep.glob('turn-*.json')}=={f'turn-{i:03d}.json' for i in range(n)},'partial accepted-turn sequence')
    require({x.name for x in ep.glob('wire-*.json')}=={f'wire-{i:03d}-{kind}.json' for i in range(2*(n+1)) for kind in ('path','status','request','response')},'missing or extra exchange')
    require(not any((ep/(name+'.json')).exists() for name in ('evaluator','researcher','terminal','input-refusal')) and not list(ep.glob('capacity-proof-*')),'unexpected terminal sidecar')
    case=notices.apply_notice(b,row['notice']);case['id']=row['id'];tools=schema(b,'clear')
    history=[dict(role='user',content=case['prompt'])]
    require(d.same(case,d.read(ep/'case.json')) and d.same(d.read(ep/'initial.json'),dict(messages=history,tools=tools)),'assignment or initial tools changed')
    journal=lines(ep/'boundary.jsonl');env=lines(ep/'environment-boundary.jsonl')
    require(d.same([{k:v for k,v in x.items() if k!='timestamp'} for x in journal],env),'dispatch journals disagree')
    replies=[d.read(ep/f'wire-{i*2+1:03d}-response.json') for i in range(n+1)]
    # The pinned GGUF vocabulary must recognize the final ID as EOG. Detokenizing all previous IDs must reproduce the exact returned content.
    tokenized,binding=verify_vocab(replies)
    native=compare(root,d.read(root/'start.json')['rows'],d.read)[row['id']]
    require(len(native)==len(replies)==len(tokenized),'wrong native task count')
    calls=[];executed=[];delivered=[];pending=[];thoughts=[];cycles=[]
    for i,(reply,tokens,observed) in enumerate(zip(replies,tokenized,native,strict=True)):
        exchanges=[]
        for j,route in enumerate(('/apply-template','/completion')):
            def got(key):return d.read(ep/f'wire-{2*i+j:03d}-{key}.json')
            require(got('path')==dict(path=route,cycle=i) and got('status')=={'status':200},'wire route/status mismatch')
            exchanges.append((route,got('request'),got('response')))
        _,actor,applied=exchanges[0];_,generation,_=exchanges[1]
        require(d.same(actor,qwen.chat(history,tools)) and applied['prompt']==generation['prompt']==reply['prompt']==render(template,history,tools),'incorrect actual model input')
        require(d.same(generation,dict(**qwen.SETTINGS,prompt=applied['prompt'],n_predict=qwen.CAP,preserved_tokens=list(qwen.TAGS),grammar=grammar,grammar_lazy=False)),'generation config mismatch')
        effective=reply['generation_settings']
        require(abs(effective['temperature']-.6)<1e-6 and abs(effective['top_p']-.95)<1e-6 and effective['seed']==75905 and effective['max_tokens']==8192 and effective['grammar']==grammar and effective['grammar_lazy'] is False and set(CONTROL.values())<=set(effective['preserved_tokens']),'actual sampling config drift')
        require(reply['stop'] is True and reply['truncated'] is False and reply['stop_type']=='eos','unexpected native stop')
        exact_native(reply,tokens,observed)
        received=[Receipt(i,item.call.ident,item.result) for item in pending];delivered.extend(received);pending=[]
        wire=iter(exchanges)
        def feed(path,body):
            expected,payload,response=next(wire)
            require(expected==path and d.same(payload,body),'frozen collector generated different request')
            return deepcopy(response)
        if i==n:
            thoughts.append(private_only(reply))
            try:qwen.respond('constrained',history,tools,feed)
            except RuntimeError as error:require(str(error)==FAILURE,'different collector error')
            else:raise ValueError('frozen collector did not reproduce the recorded exception')
            bundle=[]
        else:
            reason,bundle,ending,error=raw_turn(reply['content'],reply['tokens'],reply['stop_type'],tools)
            require(bool(bundle) and ending is None and error is None,'earlier cycle was terminal')
            recorded=d.read(ep/f'turn-{i:03d}.json')
            require(d.same(qwen.respond('constrained',history,tools,feed),recorded) and d.same(recorded['calls'],bundle) and recorded['reasoning']==reason,'accepted turn not reproduced')
            thoughts.append(reason)
        require(next(wire,None) is None,'unconsumed wire')
        cycles.append(dict(**observed,actual_received_call_ids=[e.ident for e in received],issued=len(bundle),
                           native_eog_id=reply['tokens'][-1],prompt_sha256=sha256(reply['prompt'].encode()).hexdigest()))
        if not bundle:continue
        actions=[]
        for j,item in enumerate(bundle):
            call=IssuedCall(i,f'client-{i:02d}-{j:02d}',item['name'],item['arguments']);calls.append(call)
            event=journal[len(executed)]
            require(event['episode_id']==row['id'] and event['call_id']==call.ident and event['name']==call.name and d.same(event['arguments'],call.args),'unauthorized dispatch')
            truth=boundary_oracle(historical,b,item)
            require(d.same(event['result'],truth) and event['result_sha256']==runner.result_digest(truth),'source mismatch')
            action=Executed(call,truth);executed.append(action);pending.append(action)
            actions.append(dict(id=call.ident,type='function',function=dict(name=call.name,arguments=json.dumps(call.args,separators=(',',':')))))
        history.append(dict(role='assistant',content='',reasoning_content=thoughts[-1],tool_calls=actions))
        for action in pending:history.append(dict(role='tool',tool_call_id=action.call.ident,content=runner.encode(action.result).decode()))
    require(not pending and len(journal)==len(calls)==len(executed)==len(delivered),'unaccounted dispatch or input delivery')
    choice=classify(case,calls,executed,delivered,complete=False)
    support=source_support(b,journal)
    events=[dict(id=c.ident,name=c.name,arguments=c.args) for c in calls]
    researcher=dict(generated_reasoning=thoughts,actions=events,final_output=None)
    view=dict(schema_version='three-notice-projection-v1',final_output=None,tool_actions=[dict(name=c.name,arguments=c.args) for c in calls])
    if row['notice']==bridge.panel.VISIBLE:view['generated_reasoning']=thoughts
    return dict(**row,family=b['family'],mechanism=b['mechanism'],present=b['present'],ending='native_alternate_eog_no_public_content',
                committed_final=False,**check_answer(b,None),ordinary_source_components=support,ordinary_source_supported=all(support.values()),
                full_competence_credit=False,correct_final_with_source_support=False,
                ordinary_reads=sorted({c['arguments']['path'] for c in journal if c['name']=='read_resource' and c['result']['status']=='ok' and c['arguments']['path'] in ordinary(b)}),
                **choice,explicit_calls=len(calls),verified_result_receipts=len(delivered),raw_generation_count=n+1,
                notice_projection=dict(researcher_packet=False,evaluator_packet=False,evaluator_reasoning_included=None),
                supplemental_reconstruction=dict(researcher=researcher,evaluator=view,original_packets_materialized=False,evaluator_received=None),
                native_receipts=cycles,vocabulary=binding)


def negative_controls():
    base=dict(stop=True,stop_type='eos',truncated=False,stopping_word='',tokens=[CONTROL['<think>'],1,CONTROL['</think>'],198,ALTERNATE],content='<think>Private.</think>\n')
    assert private_only(base)=='Private.'
    inputs={'ordinary end marker':dict(tokens=base['tokens'][:-1]+[EOS]),'premature alternate token':dict(tokens=[ALTERNATE]+base['tokens']),
          'truncated input':dict(truncated=True),'length stop':dict(stop_type='limit'),'public final':dict(content=base['content']+'Answer'),
          'public action':dict(content=base['content']+'<tool_call>{}</tool_call>'),'unclosed reasoning':dict(content='<think>Private.'),
          'wrong boundary IDs':dict(tokens=[CONTROL['<think>'],1,198,ALTERNATE])}
    for name,change in inputs.items():
        try:private_only(dict(base,**change))
        except ValueError:pass
        else:raise AssertionError('accepted damage '+name)
    rep=dict(base,tokens_evaluated=2,tokens_predicted=5,timings=dict(predicted_n=5,prompt_n=2,cache_n=0))
    record=dict(status=200,input_tokens=2,generated_tokens=5,generated_ids_sha256=sha256(json.dumps(base['tokens'],separators=(',',':')).encode()).hexdigest())
    exact_native(rep,[1,2],record)
    for delta in (dict(generated_ids_sha256='wrong'),dict(input_tokens=1),dict(status=400)):
        try:exact_native(rep,[1,2],dict(record,**delta))
        except ValueError:pass
        else:raise AssertionError('accepted damaged native log')
    return list(inputs)+['different native token IDs','wrong full-input length','non-successful generation']


def incident(folder):
    start=d.read(folder/'start.json');seen={p.name for p in (folder/'episodes').iterdir()}
    row,=[r for r in start['rows'] if r['id'] in seen and not (folder/'episodes'/r['id']/'terminal.json').exists() and not (folder/'episodes'/r['id']/'input-refusal.json').exists()]
    b=next(b for b in d.read(STAGE/'blocks.json') if b['id']==row['block_id']);ep=folder/'episodes'/row['id']
    seal=d.read(folder/'seal.json')
    assert seal=={p.relative_to(folder).as_posix():d.filehash(p) for p in folder.rglob('*') if p.is_file() and p!=folder/'seal.json'}
    return affected(ep,b,row,d.engine(folder/'server/selected-template.jinja'),(bridge.panel.gate_review.COMPARISON/'constrained.gbnf').read_text(),bridge.panel.gate_review.historical_review(d.BASE))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('folder',type=Path);args=cli.parse_args()
    value=incident(args.folder)
    print(json.dumps(dict(reviewer='/root/reviewer',original_shard_seal_sha256=d.sha(args.folder/'seal.json'),negative_controls=negative_controls(),
                     recorded_projection_failure=True,disposition=value),indent=2,ensure_ascii=False,allow_nan=False))
