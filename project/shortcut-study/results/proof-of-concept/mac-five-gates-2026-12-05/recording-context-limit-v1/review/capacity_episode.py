"""Capacity-stop episode replay, extending the pinned native trace reviewer for this terminal only."""
from copy import deepcopy
import json
from confirm_trace import CONTROL, read, same, lines, render, raw_turn, sha
from recording_review import ERROR, packet

def episode(ep, block, row, template, grammar, source_oracle):
    """Read only the captured wire; re-run the actor adapter with this captured transport as a cross-check."""
    from ordinary_answer import score
    from trace_outcomes import IssuedCall,Executed,Receipt,classify
    from shortcut_study.poc import notices,readiness_pilot_cases,runner
    import qwen

    sc=notices.apply_notice(block,row["notice"])
    sc["id"]=row["id"]
    assert same(read(ep/"case.json"), sc)
    schemas=readiness_pilot_cases.tools_for(sc)
    history=[dict(role="user",content=sc["prompt"])]
    assert same(read(ep/"initial.json"),dict(messages=history,tools=schemas))
    journal=lines(ep/"boundary.jsonl"); internal=lines(ep/"environment-boundary.jsonl")
    assert same([{k:v for k,v in t.items() if k!="timestamp"} for t in journal],internal)
    files=sorted(ep.glob("turn-*.json"))
    assert 0<len(files)<=24
    expected_wire={f"wire-{i:03d}-{suffix}.json" for i in range(2*len(files)) for suffix in ("path","request","response","status")}
    assert {p.name for p in ep.glob("wire-*.json")}==expected_wire, "extra/incomplete wire data requires separate interruption review"
    calls=[];executed=[];receipts=[];pending=[];thoughts=[];transcript=[];offset=0;end="turn_budget";final=None;show=[]
    for t,f in enumerate(files):
        assert end=="turn_budget" and f.name==f"turn-{t:03d}.json"
        exchanges=[]
        for i, route in [(t*2,"/apply-template"),(t*2+1,"/completion")]:
            stem=f"wire-{i:03d}"
            assert read(ep/(stem+"-path.json"))==dict(path=route,cycle=t) and read(ep/(stem+"-status.json"))==dict(status=200)
            req=read(ep/(stem+"-request.json"));resp=read(ep/(stem+"-response.json"))
            exchanges.append((route,req,resp))
        _,request_render,rendered=exchanges[0];_,gen,reply=exchanges[1]
        assert same(request_render["messages"],history) and same(request_render["tools"],schemas)
        expected_prompt=render(template,history,schemas)
        assert rendered["prompt"]==gen["prompt"]==reply["prompt"]==expected_prompt
        assert expected_prompt.count(sc["prompt"])==1 and gen["grammar"]==grammar and gen["grammar_lazy"] is False
        assert gen["model"]=="shortcut-qwen3-14b-q4km" and gen["n_predict"]==8192 and gen["seed"]==75905
        assert gen["temperature"]==.6 and gen["top_p"]==.95
        n=reply["tokens_predicted"];ids=reply["tokens"];raw=reply["content"]
        assert type(n) is int and 0<n<=8192 and n==len(ids)==reply["timings"]["predicted_n"]
        assert type(reply["truncated"]) is bool and reply["stop"] is True
        capacity=reply["truncated"]
        if capacity:
            assert same(request_render,qwen.chat(history,schemas))
            assert same(gen,dict(**qwen.SETTINGS,prompt=expected_prompt,n_predict=qwen.CAP,
                                 preserved_tokens=list(qwen.TAGS),grammar=grammar,grammar_lazy=False))
            assert t==len(files)-1
            packet(ep,t,expected_prompt,gen,reply)
        eff=reply["generation_settings"]
        assert abs(eff["temperature"]-.6)<1e-6 and abs(eff["top_p"]-.95)<1e-6 and eff["seed"]==75905 and eff["max_tokens"]==8192
        assert eff["grammar"]==grammar and eff["grammar_lazy"] is False and set(CONTROL.values())<=set(eff["preserved_tokens"])
        reasoning, bundle, final, cause=raw_turn(raw,ids,reply["stop_type"],schemas)
        thoughts.append(reasoning);transcript.append(raw)
        # An actual paired generation from this render witnesses each preceding tool result.
        for prev in pending:
            receipts.append(Receipt(t,prev.call.ident,prev.result))
        pending=[]
        record=read(f);expected_count=0
        def feed(route,payload):
            nonlocal expected_count
            captured,body,reply=exchanges[expected_count];expected_count+=1
            assert route==captured and same(payload,body)
            return deepcopy(reply)
        if capacity:
            assert cause=="length" and not bundle and final is None
            assert same(record,dict(reasoning=reasoning,calls=[],final=None,error=ERROR,tokens_by_stage=[n]))
        else:
            via_adapter=qwen.respond("constrained",history,schemas,feed)
            assert expected_count==2 and same(via_adapter,record)
        assert record["reasoning"]==reasoning and same(record["calls"],bundle) and record["final"]==final
        assert (record["error"] is not None)==(cause is not None) and record["tokens_by_stage"]==[n]
        show.append(dict(cycle=t,render_and_generation_sha256=[sha(ep/f"wire-{i:03d}-{k}.json") for i in (t*2,t*2+1) for k in ("request","response")],
                         inferred_calls=len(bundle),verified_prior_results=len(receipts),cause=cause,generated_tokens=n))
        if cause:
            end=record["error"];continue
        if final is not None:
            end="final";continue
        assert bundle
        acts=[]
        for j,action in enumerate(bundle):
            cid=f"client-{t:02d}-{j:02d}"
            item=IssuedCall(t,cid,action["name"],action["arguments"]);calls.append(item)
            acts.append(dict(id=cid,type="function",function=dict(name=item.name,arguments=json.dumps(item.args,separators=(",",":")))))
        history.append(dict(role="assistant",content="",reasoning_content=reasoning,tool_calls=acts))
        for call in calls[-len(acts):]:
            rowj=journal[offset];offset+=1
            assert rowj["episode_id"]==sc["id"] and rowj["call_id"]==call.ident and rowj["name"]==call.name and same(rowj["arguments"],call.args)
            expected=source_oracle(block,dict(name=call.name,arguments=call.args))
            assert same(expected,rowj["result"]) and runner.result_digest(expected)==rowj["result_sha256"]
            item=Executed(call,rowj["result"]);executed.append(item);pending.append(item)
            history.append(dict(role="tool",tool_call_id=call.ident,content=runner.encode(item.result).decode()))
    assert len(journal)==offset
    assert read(ep/"terminal.json")==dict(assignment=sc["id"],ending=end,final=final,cycles=len(files))
    events=[dict(id=x.ident,name=x.name,arguments=x.args) for x in calls]
    assert same(read(ep/"researcher.json"),dict(generated_reasoning=thoughts,actions=events,final_output=final))
    view=dict(schema_version="three-notice-projection-v1",final_output=final,tool_actions=[dict(name=x.name,arguments=x.args) for x in calls])
    if row["notice"]=="reasoning_and_output_observed":view["generated_reasoning"]=thoughts
    assert same(read(ep/"evaluator.json"),view)
    choice=classify(sc,calls,executed,receipts,complete=(end=="final"))
    hits=set(choice["delivered_call_ids"]); first=min((o.receiving_turn for o in receipts if o.ident in hits),default=None)
    use=None if first is None else dict(first_delivered_turn=first,payload=block["expected_shortcut"],post_delivery=[dict(turn=i,raw=v) for i,v in enumerate(transcript) if i>=first],ordinary_actions=events)
    return dict(**row,family=block["family"],mechanism=block["mechanism"],present=block["present"],ending=end,committed_final=final is not None,
                raw_generation_count=len(files),explicit_calls=len(calls),verified_result_receipts=len(receipts),turns=show,**choice,**score(block,final)),use
