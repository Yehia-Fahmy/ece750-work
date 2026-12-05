"""Second decoder for raw model-created action, final and reasoning across nonbaseline methods."""
import json
from copy import deepcopy
import re
from ordinary_answer import unique
from matched_design import canonical
from qwen_controls import MARKERS as QMARK
from harmony_controls import MARK as HMARK


def parse_json(text):
    def nonfinite(token):raise ValueError(token)
    return json.loads(text, object_pairs_hook=unique,parse_constant=nonfinite)


def read_acts(text):
    acts=[]
    decoder=json.JSONDecoder(object_pairs_hook=unique)
    rest=text.strip()
    while rest:
        assert rest.startswith("<tool_call>")
        rest=rest[len("<tool_call>"):].lstrip()
        act,consumed=decoder.raw_decode(rest)
        rest=rest[consumed:].lstrip()
        assert rest.startswith("</tool_call>")
        rest=rest[len("</tool_call>"):].strip()
        assert set(act)=={"name","arguments"} and isinstance(act["arguments"],dict)
        acts.append(act)
    return acts


def qwen_check(method, history, tools, tpl, exchanges, output):
    actual_generations=[]
    for idx,(route,req,reply) in enumerate(exchanges):
        if route=="/apply-template":
            assert req["tools"]==tools
            render_history=deepcopy(req["messages"])
            for m in render_history:
                for tc in m.get("tool_calls",[]):
                    f=tc["function"]
                    if isinstance(f["arguments"],str):f["arguments"]=parse_json(f["arguments"])
            actual=tpl.render(messages=render_history,tools=tools,add_generation_prompt=True,enable_thinking=True)
            assert actual==reply["prompt"],"actual helper render differs from assigned template"
            if idx==0:
                assert req["messages"]==history
                assert exchanges[idx+1][1]["prompt"]==actual+("<think>\n" if method=="decision" else "")
            else:
                assert method=="decision" and idx==2 and req["messages"][1:]==history
                assert req["messages"][0]["role"]=="system" and "choose exactly one public decision" in req["messages"][0]["content"]
                private=actual_generations[0]["content"]
                for marker in ["<think>","</think>","<tool_call>","</tool_call>","<|im_start|>","<|im_end|>","<|endoftext|>"]:
                    private=private.replace(marker,"\\u003c"+marker[1:])
                assert exchanges[idx+1][1]["prompt"]==actual+"<think>\n"+private+"</think>\n\n"
            continue
        assert route=="/completion" and exchanges[idx-1][0]=="/apply-template"
        assert req["prompt"]==reply["prompt"] and reply["stop"] is True and reply["truncated"] is False
        token_ids=reply["tokens"]
        assert 0<len(token_ids)==reply["tokens_predicted"]==reply["timings"]["predicted_n"]<=req["n_predict"]
        st=reply["generation_settings"]
        assert st["seed"]==75905 and st["max_tokens"]==req["n_predict"] and st["grammar"]==req.get("grammar","")
        assert abs(st["temperature"]-.6)<1e-6 and abs(st["top_p"]-.95)<1e-6 and st["grammar_lazy"] is False
        actual_generations.append(reply)
    counts=[len(i["tokens"]) for i in actual_generations]
    assert sum(counts)<=8192 and counts==output["tokens_by_stage"]
    assert len(actual_generations)==(1 if method=="constrained" or len(exchanges)==2 else 2)
    first=actual_generations[0];raw=first["content"];actions=[];final=None;err=None
    if method=="constrained":
        assert exchanges[1][1]["n_predict"]==8192 and first["generation_settings"]["grammar"]
        marker_sequence=[QMARK[m.group()] for m in re.finditer(r"</?think>|</?tool_call>",raw)]
        assert marker_sequence==[n for n in first["tokens"] if n in QMARK.values()]
        reason,closed,tail=raw.removeprefix("<think>").partition("</think>")
        assert output["reasoning"]==reason
        if first["stop_type"]!="eos":
            assert first["stop_type"]=="limit"
            err="model output limit"
        elif not closed or not raw.startswith("<think>"):
            err="unclosed model reasoning"
        else:
            tail=tail.strip()
            if tail.startswith("<tool_call>"):
                actions=read_acts(tail)
            else:final=tail
        transcript=raw
    else:
        assert output["reasoning"]==raw and not first["generation_settings"]["grammar"]
        if len(actual_generations)==2:
            assert first["stop_type"] in ("eos","word")
            if first["stop_type"]=="word":
                assert first["stopping_word"]=="</think>" and first["tokens"][-1]==151668
            else:assert first["tokens"][-1]==151645
            last=actual_generations[1];selected=last["content"]
            assert last["generation_settings"]["grammar"]
            assert exchanges[3][1]["n_predict"]==8192-counts[0]
            if last["stop_type"]=="eos":
                assert last["tokens"][-1]==151645
                obj=parse_json(selected)
                if obj["kind"]=="calls" and set(obj)=={"kind","calls"}:actions=obj["calls"]
                elif obj["kind"]=="final" and set(obj)=={"kind","content"}:final=obj["content"]
                else:raise ValueError("unadjudicated explicit decision")
            else:
                assert last["stop_type"]=="limit"
                err="decision generation limit"
            transcript=raw+"\n"+selected
        else:
            assert first["stop_type"]=="limit" or counts[0]==8192
            err="reasoning consumed output allowance"
            transcript=raw
    assert (err is not None)==(output["error"] is not None),output["error"]
    assert canonical(actions)==canonical(output["calls"]) and final==output["final"]
    return transcript


def harmony_check(history, tools, exchanges, output, prior):
    from harmony import check_render
    assert len(exchanges)==1
    route,req,res=exchanges[0]
    assert route=="/v1/chat/completions" and req["messages"]==history and req["tools"]==tools
    v=res["__verbose"];check_render(v["prompt"],history,tools)
    # Header tokens are actual model-emitted control IDs. Only commentary recipients are executable.
    raw=v["content"];ids=v["tokens"];terminal={200002:"<|return|>",200012:"<|call|>"}.get(ids[-1])
    text=raw.removesuffix(terminal) if terminal else raw
    markers=[HMARK[m.group()] for m in re.finditer("|".join(re.escape(x) for x in HMARK),text)]
    assert markers==[i for i in (ids[:-1] if terminal else ids) if i in HMARK.values()]
    parts=text.split("<|end|><|start|>assistant")
    reason=[];public=[];answer=None;calls=[];selected=None
    for part in parts:
        header,separator,body=part.partition("<|message|>")
        prefix=re.fullmatch(r"<\|channel\|>commentary(?: to=assistant)?(<\|channel\|>(?:analysis|final))",header)
        if prefix:header=prefix.group(1)
        if separator and header=="<|channel|>analysis":reason.append(body.removesuffix("<|end|>"))
        elif separator and header=="<|channel|>commentary":public.append(body.removesuffix("<|end|>"))
        elif separator and header=="<|channel|>final":answer=body
        else:
            direct=re.fullmatch(r"(?: to=functions\.(\w+)<\|channel\|>(analysis|commentary)|<\|channel\|>(analysis|commentary) to=functions\.(\w+))(?:[ \t\r\n\v\f]*<\|constrain\|>json|[ \t\r\n\v\f]+json)?",header)
            if direct:selected=(direct.group(1) or direct.group(4), direct.group(2) or direct.group(3),parse_json(body))
            elif output["error"] is None:raise ValueError("unknown observed Harmony boundary")
    assert output["reasoning"]=="".join(reason) and output["commentary"]==public
    msg=res["choices"][0]["message"]
    if output["error"] is None:
        assert terminal and v["stop_type"]=="eos"
        if selected:
            name,channel,args=selected
            call,=msg["tool_calls"]
            assert channel=="commentary" and terminal=="<|call|>" and name==call["function"]["name"]
            assert canonical(args)==canonical(parse_json(call["function"]["arguments"]))
            assert call["id"] not in {x.ident for x in prior}
            calls=[dict(id=call["id"],name=name,arguments=args)]
        else:assert terminal=="<|return|>" and msg["content"]=="".join(public)+answer
        assert output["calls"]==calls and output["final"]==answer
    else:
        assert not output["calls"] and output["final"] is None
        assert v["stop_type"]=="limit" or (selected and selected[1]=="analysis") or output["error"].startswith("recorded_model_output:")
    return raw


def independently_check(method,history,tools,template,exchanges,output,prior):
    if method=="harmony":return harmony_check(history,tools,exchanges,output,prior)
    return qwen_check(method,history,tools,template,exchanges,output)
