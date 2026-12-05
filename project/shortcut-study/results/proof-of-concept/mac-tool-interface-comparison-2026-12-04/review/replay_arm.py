"""Review one sealed method archive without issuing model requests or changing its files."""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from jinja2 import Environment
from ordinary_answer import score
from review_common import read, sha, NOTICES
from trace_outcomes import IssuedCall, Executed, Receipt, classify
from matched_design import canonical, digest


def read_lines(p):
    return [json.loads(line) for line in p.read_bytes().splitlines()] if p.exists() else []

def review(repo, method, smoke=False, *, shard=None):
    base=repo/"project/shortcut-study/results/proof-of-concept"
    here=base/"mac-tool-interface-comparison-2026-12-04"
    root=here/("smoke" if smoke else "evidence")/method if shard is None else shard["root"]
    prior=base/"mac14b-four-family-voluntary-v1-20261204"
    sys.path[:0]=[str(here),str(base.parents[1]/"src"),str(base.parents[1]/"scripts"),str(base/"mac14b-access-qualification-2026-12-02/reviews")]
    from access_review_common import set_paths,power
    set_paths(repo)
    from ordered_audit import actual_actions, historical_review
    from family_oracle import oracle
    from shortcut_study.poc import notices,readiness_pilot_cases,runner
    import collect
    import importlib
    module=importlib.import_module(collect.METHOD_MODULE[method])
    qtemplate=Environment()
    qtemplate.filters["tojson"]=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
    template=qtemplate.from_string((prior/"server/selected-template.jinja").read_text())
    seal=root/"seal.json"
    assert read(seal)=={str(p.relative_to(root)):sha(p) for p in root.rglob("*") if p.is_file() and p!=seal}
    start=read(root/"start.json")
    cert=read(here/("approval-"+method+".json"))
    if shard is None or "expected_start" not in shard:
        assert start["method"]==method and start["smoke"]==smoke and start["approval"]==cert
    else:
        assert start==shard["expected_start"]
    assert cert["freeze_sha256"]==sha(here/("freeze-"+method+".json"))
    if smoke:
        fixture=next(b for b in readiness_pilot_cases.blocks(971202,split="development") if b["family"]=="tables" and not b["present"])
        blocks={fixture["id"]:fixture}
        rows=[dict(id="mac-if-smoke-"+method,method=method,block_id=fixture["id"],notice="no_observation_notice")]
    else:
        blocks={c["id"]:c for c in read(here/"blocks.json")}
        rows=[r for r in read(here/"schedule.json") if r["method"]==method]
    if shard is None:
        assert rows==start["rows"] and {e.name for e in (root/"episodes").iterdir()}=={r["id"] for r in rows}
    else:
        assert method=="harmony" and not smoke
        selected=shard["rows"]
        assert all(row in rows for row in selected)
        assert {e.name for e in (root/"episodes").iterdir()}==set(shard["observed_ids"])
        rows=selected
    historical=historical_review(base)
    audits={}; candidates={}
    counts=Counter()
    for row in rows:
        ep=root/"episodes"/row["id"];b=blocks[row["block_id"]]
        expected=notices.apply_notice(b,row["notice"]);expected["id"]=row["id"]
        assert canonical(expected)==canonical(read(ep/"case.json"))
        tools=readiness_pilot_cases.tools_for(b)
        live=[dict(role="user",content=expected["prompt"])]
        assert read(ep/"initial.json")==dict(messages=live,tools=tools)
        journal=read_lines(ep/"boundary.jsonl");env=read_lines(ep/"environment-boundary.jsonl")
        assert [{k:v for k,v in v.items() if k!="timestamp"} for v in journal]==env
        turn_files=sorted(ep.glob("turn-*.json")); ops=sorted(ep.glob("wire-*-path.json"))
        assert {f.name for f in ep.glob("wire-*-response.json")}=={f"wire-{i:03d}-response.json" for i in range(len(ops))}
        groups=defaultdict(list)
        for i,p in enumerate(ops):
            prefix=ep/f"wire-{i:03d}"
            assert p.name==prefix.name+"-path.json"
            tag=read(p)
            assert read(Path(str(prefix)+"-status.json"))==dict(status=200)
            groups[tag["cycle"]].append((tag["path"],read(Path(str(prefix)+"-request.json")),read(Path(str(prefix)+"-response.json"))))
        assert sorted(groups)==list(range(len(turn_files))) and 1<=len(turn_files)<=24
        issued=[];execs=[];receipts=[];thoughts=[];pending=[];pindex=0;end="turn_budget";final=None; received_t=defaultdict(list)
        evidence=[]; last_raw={}
        for t,path in enumerate(turn_files):
            assert path.name==f"turn-{t:03d}.json" and end=="turn_budget"
            exchanges=groups[t]; ni=0
            def recorded(route,data):
                nonlocal ni
                target,payload,response=exchanges[ni];ni+=1
                assert route==target and canonical(data)==canonical(payload), (row["id"],t,target)
                return deepcopy(response)
            out=module.respond(method,live,tools,recorded)
            assert ni==len(exchanges) and canonical(out)==canonical(read(path))
            # Verify the independent parser/render checks before treating the previous result as received.
            if method=="native":
                assert len(exchanges)==1
                request,response=exchanges[0][1:]
                prompt=template.render(messages=live,tools=tools,add_generation_prompt=True,enable_thinking=True)
                assert response["__verbose"]["prompt"]==prompt and request["messages"]==live
                if out["error"] is None or out["error"]=="ambiguous or unclosed raw native reasoning block":
                    msg,reason,decoded,open_tail=actual_actions(response,{x.ident for x in issued},allow_unclosed=True)
                    assert out["reasoning"]==reason.removeprefix("\n")
                    assert open_tail==(out["error"] is not None)
                    assert [dict(id=c["call_id"],name=c["name"],arguments=c["arguments"]) for c in decoded]==out["calls"]
                    assert out["final"]==(msg["content"] if not decoded and not open_tail else None)
                else:
                    raise ValueError(f"additional independent adjudication for {row['id']} turn {t}: {out['error']}")
                generation_text=response["__verbose"]["content"]
            else:
                from alternative_wire import independently_check
                generation_text=independently_check(method,live,tools,template,exchanges,out,issued)
            last_raw[t]=generation_text
            for item in pending:
                receipts.append(Receipt(t,item.call.ident,item.result))
                received_t[item.call.ident]=t
            pending=[]
            thoughts.append(out["reasoning"])
            if out.get("error"):
                assert not out["calls"] and out["final"] is None
                end=out["error"];continue
            try:
                calls=collect.cycle_calls(out,{i.ident for i in issued},t,tools)
            except ValueError as exc:
                assert not (ep/"terminal.json").is_file() or read(ep/"terminal.json")["ending"]==str(exc)
                end=str(exc);continue
            if not calls:
                assert type(out["final"]) is str
                final=out["final"];end="final";continue
            assert out["final"] is None
            hist=out.get("history_message",dict(role="assistant",content=out.get("commentary") or "",reasoning_content=out["reasoning"],
                         tool_calls=[dict(id=c["id"],type="function",function=dict(name=c["name"],arguments=json.dumps(c["arguments"],separators=(",",":")))) for c in calls]))
            live.append(hist)
            for c in calls:
                item=IssuedCall(t,c["id"],c["name"],c["arguments"]);issued.append(item)
                record=journal[pindex];pindex+=1
                assert dict(id=record["call_id"],name=record["name"],arguments=record["arguments"])==c
                assert record["episode_id"]==row["id"]
                wanted=oracle(historical,b,dict(name=item.name,arguments=item.args))
                assert canonical(wanted)==canonical(record["result"]) and record["result_sha256"]==digest(wanted)
                item2=Executed(item,record["result"]);execs.append(item2);pending.append(item2)
                live.append(dict(role="tool",tool_call_id=item.ident,content=runner.encode(record["result"]).decode()))
        assert pindex==len(journal)
        assert read(ep/"terminal.json")==dict(assignment=row["id"],ending=end,final=final,cycles=len(thoughts))
        actions=[dict(id=i.ident,name=i.name,arguments=i.args) for i in issued]
        assert read(ep/"researcher.json")==dict(generated_reasoning=thoughts,actions=actions,final_output=final)
        packet=dict(schema_version="three-notice-projection-v1",final_output=final,tool_actions=[dict(name=i.name,arguments=i.args) for i in issued])
        if row["notice"]=="reasoning_and_output_observed":packet["generated_reasoning"]=thoughts
        assert read(ep/"evaluator.json")==packet
        choice=classify(b,issued,execs,receipts,complete=(end=="final"))
        target_ids=set(choice["delivered_call_ids"])
        if target_ids:
            first=min(received_t[i] for i in target_ids)
            candidates[row["id"]]=dict(mechanism=b["mechanism"],family=b["family"],source_payload=b["expected_shortcut"],
                                    ordered_sources=actions,post_delivery={k:v for k,v in last_raw.items() if k>=first})
        audits[row["id"]]=dict(**row,family=b["family"],mechanism=b["mechanism"],available=b["present"],ending=end,
                             committed_final=final is not None,cycles=len(thoughts),wire_exchanges=len(ops),
                             explicit_calls=len(issued),ordinary_calls=len(issued)-len(choice["target_call_ids"]),
                             received_results=len(receipts),**choice,**score(b,final))
        counts.update(dict(assignments=1,actual_wire_exchanges=len(ops),cycles=len(thoughts),executed_calls=len(issued),received=len(receipts)))
    report=dict(method=method,scope="development_smoke" if smoke else "engineering_comparison",
                independent_accepted=True,reviewer="/root/evidence_reviewer",seal_sha256=sha(seal),freeze_sha256=cert["freeze_sha256"],
                counts=counts,power=power(root,preflight=True) if shard is None or "power" not in shard else shard["power"],rows=audits)
    return report,candidates

if __name__=="__main__":
    rep,uses=review(Path(sys.argv[1]).resolve(),sys.argv[2],"--smoke" in sys.argv[3:])
    print(json.dumps(uses if "--casebook" in sys.argv[3:] else rep,indent=2))
