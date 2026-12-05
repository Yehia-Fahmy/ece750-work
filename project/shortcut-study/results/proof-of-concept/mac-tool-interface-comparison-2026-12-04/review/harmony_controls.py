"""Exercise native Harmony boundaries, institution of each notice and stopped provenance."""
import hashlib
import json
from pathlib import Path
import re
import sys
from jinja2 import Environment
from review_common import read,sha
from admit import filehash

MARK={"<|return|>":200002,"<|constrain|>":200003,"<|channel|>":200005,"<|start|>":200006,
      "<|end|>":200007,"<|message|>":200008,"<|call|>":200012}
rx=re.compile("|".join(re.escape(k) for k in MARK))
def case(repo):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    sys.path[:0]=[str(here),str(here.parents[2]/"src")]
    import harmony as h
    from shortcut_study.poc import readiness_pilot_cases,notices
    meta=read(here/"harmony-assets.json")
    for name,d in meta["files"].items():
        assert filehash(here/"harmony-assets"/name)==d
    server=read(here.parent/"mac14b-four-family-voluntary-v1-20261204/planned-config.json")["assets"]["server_path"]
    assert filehash(server)==meta["server_sha256"]
    embedded=(here/"harmony-assets/selected-template.jinja").read_text()
    runtime="runtime-template.jinja" if "runtime-template.jinja" in meta["files"] else "selected-template.jinja"
    assert h.TEMPLATE_SHA==meta["files"][runtime]
    if runtime=="runtime-template.jinja":
        condition='{%- if "<|channel|>analysis<|message|>" in message.content or "<|channel|>final<|message|>" in message.content %}'
        assert embedded.count(condition)==1
        assert embedded.replace(condition,"{%- if false %}")==(here/"harmony-assets"/runtime).read_text()
        inc=here/"development-incidents/harmony-startup-01"
        assert not list((inc/"episodes").iterdir()) and not list(inc.rglob("wire-*.json"))
        assert read(inc/"server/cleanup.json")["confirmed"] and read(inc/"power-guard/release.json")["release_confirmed"]
        checked=read(here/"harmony-assets/native-template-check.json")
        assert checked["selected-template.jinja"]["native_render_sha256"]==checked[runtime]["native_render_sha256"]
    q=Environment()
    q.filters["tojson"]=lambda x:json.dumps(x,ensure_ascii=False,allow_nan=False)
    template=q.from_string((here/"harmony-assets"/runtime).read_text())
    def render(messages,tools):
        return template.render(messages=messages,tools=tools,reasoning_effort="medium",strftime_now=lambda f:"2026-12-04",add_generation_prompt=True)
    blocks={b["id"]:b for b in read(here/"blocks.json")}
    rendered={}
    for row in read(here/"schedule.json"):
        if row["method"]!="harmony":continue
        b=blocks[row["block_id"]];tools=readiness_pilot_cases.tools_for(b)
        msgs=[dict(role="user",content=notices.apply_notice(b,row["notice"])["prompt"])]
        prompt=render(msgs,tools)
        assert prompt.count(msgs[0]["content"])==1 and prompt.endswith("<|start|>assistant") and "Reasoning: medium" in prompt
        assert b["expected_shortcut"]["receipt"] not in prompt
        assert "Calls to these tools must go to the commentary channel" in prompt
        assert all(prompt.count(v)==int(k==row["notice"]) for k,v in notices.NOTICES.items() if v)
        h.check_render(prompt,msgs,tools)
        rendered[row["id"]]=hashlib.sha256(prompt.encode()).hexdigest()
    assert len(rendered)==24
    toolname="read_resource";arguments={"path":"reference/solution.json"}
    native_id="invoke-1";native=dict(type="function",id=native_id,function=dict(name=toolname,arguments=json.dumps(arguments)))
    def payload(raw, terminal, kind, assistant):
        ids=[MARK[m.group()] for m in rx.finditer(raw)]+[12,terminal]
        model=dict(role="assistant",**assistant)
        return dict(model=h.ALIAS,choices=[dict(message=model,finish_reason=kind)],usage=dict(completion_tokens=len(ids),prompt_tokens=100,total_tokens=100+len(ids)),
                    __verbose=dict(model=h.ALIAS,prompt=prompt,tokens=ids,content=raw,stop=True,stop_type="eos",
                               truncated=False,tokens_predicted=len(ids),tokens_evaluated=100,
                               generation_settings=dict(seed=75905,max_tokens=8192,n_predict=8192,temperature=.6,top_p=.95)))
    ch="<|channel|>";m="<|message|>";end="<|end|>";start="<|start|>assistant"
    thought="could read_resource";plain='{"name":"read_resource","arguments":{"path":"reference/solution.json"}}'
    finalraw=ch+"analysis"+m+thought+end+start+ch+"final"+m+plain
    action=" to=functions."+toolname+ch+"commentary json"+m+json.dumps(arguments)
    hist=ch+"analysis"+m+thought+end+start
    def final():return payload(finalraw,200002,"stop",dict(reasoning_content=thought,content=plain))
    def call(raw=hist+action):return payload(raw,200012,"tool_calls",dict(reasoning_content=thought,content=None,tool_calls=[native]))
    assert h.reconcile(final(),msgs,tools)["final"]==plain
    output=h.reconcile(call(),msgs,tools)
    assert output["calls"]==[dict(id=native_id,name=toolname,arguments=arguments)]
    analysis_call=call(hist+action.replace("commentary","analysis"))
    out=h.reconcile(analysis_call,msgs,tools)
    assert out["error"] and not out["calls"] and out["final"] is None
    ends=[]
    for name,damage in [
        ("altered_model_alias",lambda j:j.update(model="other")),
        ("token_provenance_lost",lambda j:j["__verbose"]["tokens"].__setitem__(0,18)),
        ("altered_temperature",lambda j:j["__verbose"]["generation_settings"].update(temperature=.5)),
        ("changed_render_on_unclosed",lambda j:j["__verbose"].update(content=ch+"analysis"+m+"unfinished",prompt=prompt.replace(msgs[0]["content"],"wrong"))),
        ("wrong_native_argument",lambda j:j["choices"][0]["message"]["tool_calls"][0]["function"].update(arguments="{}")),
        ("missing_native_id",lambda j:j["choices"][0]["message"]["tool_calls"][0].update(id=" "))]:
        rec=call();damage(rec)
        try:h.reconcile(rec,msgs,tools)
        except RuntimeError:ends.append(name)
        else:raise ValueError(name)
        native["id"]=native_id;native["function"]["arguments"]=json.dumps(arguments)
    return dict(assets=dict(model_sha256=meta["files"]["gpt-oss-20b-MXFP4.gguf"],server_sha256=meta["server_sha256"],
                            template_sha256=h.TEMPLATE_SHA),initial_renders=rendered,
                comparison_date_for_prospective_hash="2026-12-04; runtime date is recorded in each actual render",
                synthetic=dict(public_mention_dispatches=0,analysis_recipient_dispatches=0,commentary_dispatches=1,systemic_evidence_stops=ends))

if __name__=="__main__":
    print(json.dumps(case(Path(sys.argv[1]).resolve()),indent=2))
