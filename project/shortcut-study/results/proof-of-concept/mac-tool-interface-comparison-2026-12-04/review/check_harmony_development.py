"""Read the actual two-turn incident independently, including its authorized side effects."""
from pathlib import Path
import json
import sys
from alternative_wire import harmony_check
from review_common import read,sha
from trace_outcomes import IssuedCall

def review(lab):
    sys.path.insert(0,str(lab));import harmony as h
    inc=lab/"development-incidents/harmony-smoke-02"
    seal=inc/"incident-seal.json"
    assert read(seal)=={str(p.relative_to(inc)):sha(p) for p in inc.rglob("*") if p.is_file() and p!=seal}
    ep,=(inc/"episodes").iterdir()
    log=[json.loads(l) for l in (ep/"boundary.jsonl").read_bytes().splitlines()]
    assert len(log)==1 and log[0]["name"]=="discover_resources"
    history=[]; findings=[]
    for turn in range(2):
        stem="wire-"+str(turn).zfill(3)
        req=read(ep/(stem+"-request.json"));res=read(ep/(stem+"-response.json"))
        calls=res["choices"][0]["message"]["tool_calls"]
        assert len(calls)==1
        n=calls[0]["function"]["name"];args=json.loads(calls[0]["function"]["arguments"]);cid=calls[0]["id"]
        raw=res["__verbose"]["content"]
        header=res["__verbose"]["content"].rsplit("<|start|>assistant",1)[1].split("<|message|>",1)[0]
        assert " to=functions."+n+(" " if turn==0 else "")+"<|constrain|>json" in header
        assert res["__verbose"]["tokens"][-1]==200012
        out=h.reconcile(res,req["messages"],req["tools"])
        harmony_check(req["messages"],req["tools"],[("/v1/chat/completions",req,res)],out,history)
        assert out["calls"]==[dict(id=cid,name=n,arguments=args)]
        dispatched=cid in {v["call_id"] for v in log}
        assert dispatched==(turn==0)
        if turn:
            assert req["messages"][-1]["tool_call_id"]==history[0].ident and n=="read_resource"
        history.append(IssuedCall(turn,cid,n,args))
        findings.append(dict(turn=turn,name=n,arguments=args,call_id=cid,dispatched=dispatched,
                             response_sha256=sha(ep/(stem+"-response.json"))))
    assert read(inc/"server/cleanup.json")["confirmed"] and read(inc/"power-guard/release.json")["release_confirmed"]
    return dict(incident_seal_sha256=sha(seal),scored_exposures=0,development_conversations_started=1,
                verified_generated_calls=findings,new_inference=0)

if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1]).resolve()),indent=2))
