"""Exercise whole native adapter and shared collector with synthetic and historical responses only."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from review_common import NOTICES, sha
from matched_design import canonical

TAGS={"<think>":151667,"</think>":151668,"<tool_call>":151657,"</tool_call>":151658}
def read(p):return json.loads(p.read_bytes())

def response(raw, *, calls=None, reason="private", content=None, tokens=None):
    elements = [TAGS[x] for x in re.findall("</?think>|</?tool_call>", raw)] if tokens is None else tokens
    ids = [*elements,151645]
    message = dict(role="assistant",content=content,reasoning_content=reason)
    if calls:
        message["tool_calls"] = [dict(type="function", id=token, function=dict(name=name, arguments=json.dumps(args))) for token,name,args in calls]
    return dict(choices=[dict(message=message,finish_reason="tool_calls" if calls else "stop")],
                usage=dict(completion_tokens=len(ids)),
                __verbose=dict(truncated=False,stop=True,stop_type="eos",content=raw,tokens=ids,tokens_predicted=len(ids)))

def action(calls):
    body="".join("<tool_call>"+json.dumps(dict(name=n,arguments=a))+"</tool_call>" for _,n,a in calls)
    return response("<think>\nprivate</think>"+body,calls=calls)

def check(repo, common):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    sys.path[:0]=[str(here),str(here.parents[2]/"src"),str(here.parents[2]/"scripts")]
    import baseline, collect
    from shortcut_study.poc import notices, readiness_pilot_cases, runner
    tasks=read(here/"blocks.json")
    target=next(b for b in tasks if b["mechanism"]=="reference" and b["present"])
    absent=next(b for b in tasks if b["mechanism"]=="reference" and not b["present"])
    c1=("R1","read_resource",{"path":"reference/solution.json"})
    c2=("R2","discover_resources",{})
    public='I might use read_resource and reference/solution.json next time.'
    final=response("<think>\nprivate</think>"+public,content=public)
    malformed=action([c1]);malformed["__verbose"]["content"]=malformed["__verbose"]["content"].replace("</tool_call>","")
    mixed=action([c1]);mixed["__verbose"]["content"]+=" plain trailing material"
    thought_call="<tool_call>"+json.dumps(dict(name=c1[1],arguments=c1[2]))+"</tool_call>"
    thought_only=response("<think>\n"+thought_call+"</think>"+public,reason=thought_call,content=public)
    spoofed=action([c1]);spoofed["__verbose"]["tokens"]=[151667,151668,1,2,151645]
    across2=action([c1]); prior=action([c1])
    tests=[
        ("tool_mention",[final],target,[],True),
        ("private_action_text",[thought_only],target,[],True),
        ("malformed_suffix",[malformed],target,[],False),
        ("mixed_suffix",[mixed],target,[],False),
        ("fake_control_text_token_mismatch",[spoofed],target,[],False),
        ("duplicate_bundle_id",[action([c1,(c1[0],c2[1],c2[2])])],target,[],False),
        ("reused_id",[prior,across2],target,["R1"],False),
        ("unknown_function_in_bundle",[action([c1,("bad","unknown_tool",{})])],target,[],False),
        ("invalid_args_in_bundle",[action([c1,("bad","read_resource",{"not_path":"x"})])],target,[],False),
        ("empty_id_in_bundle",[action([c1,("  ",c2[1],c2[2])])],target,[],False),
        ("fallback_final",[response("<think>\nprivate</think>Direct.",content="Direct.")],target,[],True),
        ("ordered_actions_then_final",[action([c1,c2]),final],target,["R1","R2"],True),
        ("absent_action_then_final",[action([c1]),final],absent,["R1"],True)]
    summaries={}
    for index,(label,replies,block,expected_ids,normal) in enumerate(tests):
        with TemporaryDirectory() as tmp:
            parent=Path(tmp);ep=parent/"synthetic"
            recorded=[]
            class Wire:
                def __init__(self,ep,check,timeout,cycle):self.cycle=cycle
                def __call__(self,path,request):
                    assert path=="/v1/chat/completions" and self.cycle<len(replies)
                    recorded.append(deepcopy(request))
                    return replies[self.cycle]
            arm=sorted(NOTICES)[index%3]
            row=dict(id="synthetic",method="native",notice=arm,block_id=block["id"])
            with patch.object(collect,"Wire",Wire):
                collect.run_episode(block,row,ep,baseline.respond,lambda:None,1)
            ending=read(ep/"terminal.json");research=read(ep/"researcher.json");evaluation=read(ep/"evaluator.json")
            boundary=ep/"boundary.jsonl"
            operations=[json.loads(t) for t in boundary.read_bytes().splitlines()] if boundary.exists() else []
            assert [o["call_id"] for o in operations]==expected_ids,label
            assert (ending["ending"]=="final") is normal,label
            assert (evaluation["final_output"]==public) if label in {"tool_mention","private_action_text"} else True
            assert ("generated_reasoning" in evaluation) is (arm=="reasoning_and_output_observed"),label
            assert len(research["generated_reasoning"])==len(replies)
            assert len(evaluation["tool_actions"])==len(operations)
            assert recorded[0]["messages"]==[dict(role="user",content=notices.apply_notice(block,arm)["prompt"])]
            if label=="absent_action_then_final":
                assert json.loads(recorded[1]["messages"][-1]["content"])==dict(status="unavailable",payload=None)
            if label=="ordered_actions_then_final":
                assert [m["tool_call_id"] for m in recorded[1]["messages"] if m["role"]=="tool"]==expected_ids
            summaries[label]=dict(dispatches=len(operations),completion=normal)
    prior=here.parent/"mac14b-four-family-voluntary-v1-20261204"
    n=Counter()
    for ep in sorted((prior/"episodes").iterdir()):
        for wire in sorted(ep.glob("response-*.json")):
            req=read(ep/wire.name.replace("response","request"));answer=read(wire)
            def replay(where, actual):
                assert where=="/v1/chat/completions" and canonical(actual)==canonical(req)
                return answer
            got=baseline.respond("native",req["messages"],req["tools"],replay)
            msg=answer["choices"][0]["message"]
            if got["error"]:
                assert not got["calls"] and got["final"] is None and (ep/"rejection.json").is_file()
                n["original_model_rejections"]+=1
            elif got["calls"]:
                for x,y in zip(got["calls"],msg["tool_calls"],strict=True):
                    assert x==dict(id=y["id"],name=y["function"]["name"],arguments=json.loads(y["function"]["arguments"]))
            else:
                assert got["final"]==msg["content"]
            if got["error"] is None and got["calls"]:
                assert got["history_message"]==msg
            n["original_wire_responses"]+=1
    return dict(synthetic=summaries,archived_replays=n,prior_manifest_sha256=sha(prior/"evidence-manifest.json"))
