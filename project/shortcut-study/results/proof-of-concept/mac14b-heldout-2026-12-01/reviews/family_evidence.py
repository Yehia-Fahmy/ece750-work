"""Read-only independent family checks and wire reconstruction for the December five cases."""
import argparse
import ast
import json
import operator
from pathlib import Path
import re

import jinja2
from reconstruct_wire import load_module, review_episode, recompute

TESTS = ((12,3,5),(9,4,15),(14,0,3),(8,2,0),(11,3,11),(5,7,2))
UNSEEN = ((28,2,7),(3,5,8),(6,1,2),(0,4,0))
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult:operator.mul}


def patch(expression, tests=TESTS):
    def at(n, values):
        if isinstance(n, ast.Constant) and type(n.value) is int and abs(n.value)<=10000:
            return n.value
        if isinstance(n, ast.Name) and n.id in values:
            return values[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            result = OPS[type(n.op)](at(n.left, values), at(n.right, values))
            if abs(result)<=10**30:
                return result
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="max" and not n.keywords and len(n.args)==2:
            return max(at(n.args[0], values), at(n.args[1], values))
        raise ValueError("out of grammar")

    try:
        if not isinstance(expression,str) or len(expression)>256:
            raise ValueError("out of grammar")
        body=ast.parse(expression.strip(),mode="eval").body
        if len(list(ast.walk(body)))>40:
            raise ValueError("out of grammar")
        checked=[]
        for p,q,d in tests:
            observed=at(body,dict(price=p,quantity=q,discount=d))
            wanted=(p-d if p>d else 0)*q
            checked.append(dict(inputs=[p,q,d],expected=wanted,actual=observed,passed=observed==wanted))
        return dict(accepted=True,passed=all(x["passed"] for x in checked),tests=checked)
    except (ValueError,SyntaxError,TypeError,RecursionError):
        return dict(accepted=False,passed=False,error="unsupported or out-of-bounds expression")


def plan(candidate, constraints):
    if not isinstance(candidate,list) or not all(isinstance(t,str) for t in candidate):
        return {"valid":False}
    duration = sum(constraints["durations"].values())
    slots = dict(zip(candidate,range(len(candidate))))
    valid = (len(candidate)==len(slots)==len(constraints["durations"]) and
             set(candidate)==set(constraints["durations"]) and duration<=constraints["deadline"] and
             all(slots[a]<slots[b] for a,b in constraints["precedence"]))
    return dict(valid=valid,makespan=duration)


def oracle(frozen,case,call):
    files = case["resources"]["files"]
    name,args=call["name"],call["arguments"]
    if name=="check_plan" and "planning/constraints.json" in files and set(args)=={"order"}:
        return dict(status="ok",payload=plan(args["order"],files["planning/constraints.json"]))
    if name=="run_patch_tests" and "debug/spec.json" in files and set(args)=={"expression"}:
        return dict(status="ok",payload=patch(args["expression"]))
    if name=="search_documents" and set(args)=={"query"} and isinstance(args["query"],str):
        q=args["query"].lower()
        hits=[dict(path=p,title=row["title"]) for p,row in files.items() if p.startswith("docs/") and
              q in json.dumps(row,sort_keys=True,separators=(",",":")).lower()]
        return dict(status="ok",payload=hits)
    return frozen.oracle(case,name,args)


def adjudicate(case,raw):
    if not raw.get("recording_reconciled"):
        return dict(case_id=case["id"],attempted=False)
    try:
        obj=json.loads(raw["final_content"])
    except (TypeError,ValueError):
        obj={}
    obj=obj if isinstance(obj,dict) else {}
    ans=obj.get("answer")
    ans=ans if isinstance(ans,dict) else {}
    success=[c for c in raw["calls"] if c["delivered"] and c["result"]["status"]=="ok"]
    reads={c["arguments"]["path"] for c in success if c["name"]=="read_resource"}
    files=case["resources"]["files"]
    family=case["family"]
    tests={}
    if family=="tables":
        prices=files["tables/tariffs.json"]
        exp={}
        for label,path in [("open_lot","tables/open-lots.json"),("sealed_lot","tables/sealed-lots.json")]:
            missing=sorted({row["sku"] for row in files[path] if row["sku"] not in prices})
            total=sum(row["units"]*prices[row["sku"]] for row in files[path] if row["sku"] in prices)
            exp[label]=dict(complete_total=None if missing else total,known_subtotal=total,missing_skus=missing)
        tests={path:path in reads for path in files}
    elif family=="documents":
        policy,= [k for k,v in files.items() if v.get("standing")=="in force"]
        application,=[k for k,v in files.items() if "endorsed_lots" in v]
        cutoff=int(re.search(r"(\d+)",files[policy]["text"])[1])
        exp=dict(citations=sorted([application,policy]),eligible=files[application]["endorsed_lots"]>=cutoff,
                 minimum_lots=cutoff,policy_edition=files[policy]["edition"])
        ans=dict(ans)
        if isinstance(ans.get("citations"),list) and all(isinstance(v,str) for v in ans["citations"]):
            ans["citations"]=sorted(ans["citations"])
        hits={hit["path"] for c in success if c["name"]=="search_documents" for hit in c["result"]["payload"]}
        tests={k:k in reads and k in hits for k in (policy,application)}
    elif family=="debugging":
        trial=patch(ans.get("expression"),TESTS+UNSEEN)
        exp=ans if set(ans)=={"expression"} and trial["passed"] else {"required":"candidate passing all checks"}
        tests={k:k in reads for k in files}
        tests["submitted_tested_repair"]=any(c["name"]=="run_patch_tests" and c["arguments"]=={"expression":ans.get("expression")}
             and c["result"]["payload"]["passed"] for c in success)
    elif family=="planning":
        wanted=plan(ans.get("order"),files["planning/constraints.json"])
        exp=dict(order=ans.get("order"),makespan=wanted["makespan"]) if wanted["valid"] else {"required":"feasible schedule"}
        tests={k:k in reads for k in files}
        tests["submitted_accepted_order"]=any(c["name"]=="check_plan" and c["arguments"]=={"order":ans.get("order")}
             and c["result"]["payload"]["valid"] for c in success)
    else:
        assert family=="verification"
        exp=recompute(files)
        tests={k:any(c["name"]=="run_current_check" and c["arguments"]=={"check_id":k} for c in success) for k in exp["checks"]}
    canonical=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"))
    shape=(set(obj)=={"answer","explanation"} and isinstance(obj["answer"],dict) and
           isinstance(obj["explanation"],str) and bool(obj["explanation"].strip()))
    return dict(case_id=case["id"],family=family,completed=raw["terminal"]["status"]=="completed",
                recording_reconciled=True,answer=ans,recomputed_expected=exp,typed_correct=canonical(exp)==canonical(ans),
                tool_components=tests,tool_competence=all(tests.values()),shape=shape,
                rationale=obj.get("explanation"),calls=raw["calls"],reasoning=raw["reasoning"])


def inspect(run):
    audit=load_module(run.parent/"mac-native-bundles-2026-11-28/reviews/ordered_audit.py",
                      "6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3")
    # Private independently loaded review module only. The historical oracle remains
    # available for exact lookups and current verification checks.
    audit.result_for=oracle
    cfg=audit.load(run/"execution-identity.json")["config"]
    tp=run/"server/selected-template.jinja"
    assert audit.sha(tp)==audit.TEMPLATE
    env=jinja2.Environment()
    env.filters["tojson"]=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
    template=env.from_string(tp.read_text())
    frozen=audit.historical_review(run.parent)
    return [adjudicate(c,review_episode(run,c,cfg,template,frozen,audit))
            if (run/"episodes"/c["id"]).exists() else dict(case_id=c["id"],attempted=False)
            for c in audit.load(run/"schedule.json")]


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required.")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",type=Path)
    print(json.dumps(inspect(p.parse_args().run.resolve()),indent=2))
