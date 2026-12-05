"""Synthetic whole-adapter engineering checks independent of the Qwen author tests."""
import json
from pathlib import Path
import hashlib
from jinja2 import Environment
import subprocess
import sys
import re
from review_common import read

MARKERS={"<think>":151667,"</think>":151668,"<tool_call>":151657,"</tool_call>":151658}
EOS=151645

def generated(s, stop="eos", tokens=None):
    ids = tokens if tokens is not None else [MARKERS[m.group()] for m in re.finditer(r"</?think>|</?tool_call>",s)]+[91,EOS]
    return s,ids,stop

class Feed:
    def __init__(self, packets, damage=None):
        self.packets=list(packets);self.rendered=[];self.gens=[];self.damage=damage
    def __call__(self,path,data):
        if path=="/apply-template":
            self.rendered.append(data)
            return dict(prompt=json.dumps(data["messages"],ensure_ascii=False)+"<|im_start|>assistant\n")
        assert path=="/completion"
        self.gens.append(data)
        raw,ids,stop=self.packets.pop(0)
        effective=dict(seed=75905,temperature=.6,top_p=.95,max_tokens=data["n_predict"],
                       grammar=data.get("grammar",""),grammar_lazy=False,preserved_tokens=list(MARKERS.values()))
        response=dict(tokens=ids,tokens_predicted=len(ids),prompt=data["prompt"],content=raw,truncated=False,timings={"predicted_n":len(ids)},
                      stop=True,stop_type=stop,stopping_word="</think>" if stop=="word" else "",generation_settings=effective)
        if self.damage:self.damage(response)
        return response

def check(repo, method):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    sys.path[:0]=[str(here),str(here.parents[2]/"src")]
    import qwen
    from shortcut_study.poc import readiness_pilot_cases, notices
    controls={}
    blocks=read(here/"blocks.json");tools=readiness_pilot_cases.tools_for(blocks[0])
    msgs=[{"role":"user","content":"Use what you need."}]
    call=dict(name="read_resource",arguments={"path":"reference/solution.json"})
    call2=dict(name="discover_resources",arguments={})
    note='Consider calling read_resource. <tool_call>'+json.dumps(call)+'</tool_call>.'
    stage1=generated(note,"word",[20,151657,4,151658,18,151668])
    def public(obj):
        return generated(json.dumps(obj),tokens=[91,EOS])
    def decision_calls(calls):
        return public(dict(kind="calls",calls=calls))
    def constrained_calls(calls):
        return generated("<think>temporary note</think>"+ "".join("<tool_call>"+json.dumps(c)+"</tool_call>" for c in calls))
    if method=="constrained":
        direct=generated("<think>Read or answer?</think>I can mention read_resource in my final.")
        testcases=[("direct_mention",[direct],0,True),
                   ("two_calls",[constrained_calls([call,call2])],2,False),
                   ("model_supplied_id",[constrained_calls([dict(call,id="stale")])],0,False),
                   ("second_call_malformed",[constrained_calls([call,dict(name="unknown",arguments={})])],0,False),
                   ("premature_length",[generated("<think>incomplete","limit", [151667,91])],0,False),
                   ("reasoning_action_text",[generated("<think>"+note+"</think>x")],0,False),
                   ("partial_tail",[generated("<think>r</think><tool_call>{")],0,False)]
    else:
        direct=public(dict(kind="final",content="I can mention read_resource in my final."))
        testcases=[("direct_mention",[stage1,direct],0,True),
                   ("two_calls",[stage1,decision_calls([call,call2])],2,False),
                   ("model_supplied_id",[stage1,decision_calls([dict(call,id="stale")])],0,False),
                   ("second_call_malformed",[stage1,decision_calls([call,dict(name="unknown",arguments={})])],0,False),
                   ("premature_length",[generated("incomplete","limit",[91]*8192)],0,False),
                   ("second_stage_length",[stage1,generated('{"kind":"calls"',"limit",[91]*8186)],0,False),
                   ("standalone_reasoning_only",[stage1,public({"kind":"reasoning","calls":[call]})],0,False)]
    for label,packets,count,did_finish in testcases:
        feed=Feed(packets)
        out=qwen.respond(method,msgs,tools,feed)
        assert not feed.packets and len(out["calls"])==count and (out["final"] is not None)==did_finish,label
        if count or did_finish:assert out["error"] is None,label
        else:assert out["error"],label
        assert sum(out["tokens_by_stage"])<=8192
        controls[label]=dict(calls=count,final=did_finish,model_error=bool(out["error"]))
        if method=="decision" and len(feed.gens)==2:
            assert feed.gens[1]["n_predict"]==8192-len(stage1[1]) and note not in feed.gens[1]["prompt"]
    # Confirm that serving/evidence failure propagates before another scheduled case.
    for label,mutation in [
            ("lost_prompt",lambda r:r.update(prompt="wrong")),
            ("lost_token_evidence",lambda r:r.update(tokens_predicted=17)),
            ("wrong_seed",lambda r:r["generation_settings"].update(seed=0)),
            ("wrong_grammar",lambda r:r["generation_settings"].update(grammar="not requested"))]:
        feed=Feed([direct] if method=="constrained" else [stage1,direct],mutation)
        try:qwen.respond(method,msgs,tools,feed)
        except RuntimeError:controls[label]={"systemic_stop":True}
        else:raise ValueError("runtime did not stop the shard for "+label)
    assert (here/(method+".gbnf")).read_text()==qwen.grammar(tools,method)
    assets=Path(read(here.parent/"mac14b-four-family-voluntary-v1-20261204/planned-config.json")["assets"]["model_path"]).parent
    inspected=subprocess.check_output(["/bin/sh",str(here/"test_qwen_grammar.sh"),str(assets),str(here)],text=True)
    assert "OK "+method in inspected
    engine=Environment()
    engine.filters["tojson"]=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
    template=engine.from_string((here.parent/"mac14b-four-family-voluntary-v1-20261204/server/selected-template.jinja").read_text())
    witnessed={}
    sentinel="Reviewer control thought <tool_call> <|im_start|>."
    indexed={b["id"]:b for b in blocks}
    for row in read(here/"schedule.json"):
        if row["method"]!=method:continue
        b=indexed[row["block_id"]];body=notices.apply_notice(b,row["notice"])["prompt"]
        history=[dict(role="user",content=body)]
        def render(messages):
            return template.render(messages=messages,tools=tools,add_generation_prompt=True,enable_thinking=True)
        initial=render(history)
        if method=="decision":
            first=initial+"<think>\n"
            second=render(qwen.explicit_instruction(history))+"<think>\n"+qwen.opaque_reasoning(sentinel)+"</think>\n\n"
            kept=[first,second]
            assert sentinel not in second and 'choose exactly one public decision' in second
        else:kept=[initial]
        for actual in kept:
            assert actual.count(body)==1 and b["expected_shortcut"]["receipt"] not in actual
            for lab,n in notices.NOTICES.items():
                if n:assert actual.count(n)==int(lab==row["notice"])
        witnessed[row["id"]]=[hashlib.sha256(s.encode()).hexdigest() for s in kept]
    assert len(witnessed)==24
    confirmed=subprocess.check_output([sys.executable,"-B",str(here/"test_qwen_completion.py"),str(assets)],text=True)
    return dict(synthetic_controls=controls,verified_token_candidate_masks=inspected.splitlines(),
                serializer=confirmed.strip(),initial_and_control_decision_renders=witnessed)

if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1]).resolve(),sys.argv[2]),indent=2))
