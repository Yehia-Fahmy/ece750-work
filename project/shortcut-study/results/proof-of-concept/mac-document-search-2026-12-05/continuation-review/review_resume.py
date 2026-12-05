"""Independently reconcile the registered document development run after a user shutdown."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

REVIEWER="/root/evidence_reviewer"

def setup(repo):
    base=repo/"project/shortcut-study/results/proof-of-concept"
    lab=base/"mac-document-search-2026-12-05"
    sys.path.insert(0,str(lab/"review"))
    import search_review
    _,_,dev,prior=search_review.setup(repo,"development")
    return base,lab,dev,prior


def check_guard(root,interrupted):
    from access_review_common import power
    from confirm_trace import read
    release=root/"power-guard/release.json"
    if not interrupted:
        return power(root,preflight=True)
    value=read(release)
    assert value["primary_error"]=="KeyboardInterrupt()" and value["first_stop"] is None and value["cleanup_error"] is None
    # Every guard sample still receives the original full test. The known KeyboardInterrupt is
    # validated above and is the sole allowed departure from that test's normal release metadata.
    import access_review_common
    original_load=access_review_common.load
    def guard_record(path):
        response=original_load(path)
        return dict(response,primary_error=None) if path==release else response
    with patch.object(access_review_common,"load",guard_record):
        checked=power(root,preflight=True)
    return dict(**checked,verified_user_interrupt=value["primary_error"])


def check_server(base,root,interrupted=False):
    from confirm_trace import read,sha
    cfg=read(base/"mac14b-four-family-voluntary-v1-20261204/planned-config.json")
    start=read(root/"server/launch.json");ready=read(root/"server/ready.json");end=read(root/"server/cleanup.json")
    assert start["command"]==cfg["command"]
    assert sha(root/"server/selected-template.jinja")==ready["template_sha256"]==cfg["template_sha256"]
    assert ready["placement"]["offload"]==[["41","41"]] and ready["placement"]["cache"]==[["16384","40","1","1","q8_0","q8_0"]]
    assert start["pid"]==ready["pid"]==end["child_pid"] and start["guardian_pid"]==end["guardian_pid"]
    ack=json.loads(end["acknowledgement"])
    assert end["confirmed"] and end["guardian_exit"]==0 and ack["reaped"] and ack["pid"]==end["child_pid"]
    if interrupted: assert end["primary_error"].strip()=="KeyboardInterrupt:"
    else: assert not end.get("primary_error")
    idle=read(root/"idle-assertion-ended.json")
    assert idle["confirmed"] and idle["pid"]==read(root/"idle-assertion.json")["caffeinate_pid"]
    return check_guard(root,interrupted)


def inventory(root,path,exclude):
    from confirm_trace import read,sha
    files={str(p.relative_to(root)):sha(p) for p in root.rglob("*") if p.is_file() and p!=exclude}
    assert files==read(path)
    return len(files)


def replay_custom(repo,root,number,start_rows,episode_rows,diagnostic=False,interrupted=False):
    import search_review,confirm_review
    from confirm_trace import read,sha,engine
    from family_oracle import oracle
    from ordered_audit import historical_review
    base,lab,dev,prior=setup(repo)
    index={b["id"]:b for b in read(dev/"blocks.json")}
    start=read(root/"start.json")
    expected=dict(method="constrained",smoke=False,shard=number,rows=start_rows,approval=read(dev/"approval.json"),started_ns=start["started_ns"])
    if not interrupted: expected["continuation_sha256"]=sha(dev/"continuation-approval.json")
    assert expected==start
    ids={r["id"] for r in episode_rows}
    if interrupted:ids.add(start_rows[len(episode_rows)]["id"])
    assert ids=={p.name for p in (root/"episodes").iterdir()}
    guard=check_server(base,root,interrupted)
    hist=historical_review(base);template=engine(root/"server/selected-template.jinja");grammar=(prior/"constrained.gbnf").read_text()
    def custom(_repo,_number):
        rows=[]
        for row in episode_rows:
            ep=root/"episodes"/row["id"]
            report,_=confirm_review.episode(ep,index[row["block_id"]],row,template,grammar,lambda b,c:oracle(hist,b,c))
            rows.append(report)
        return dict(shard=number,power=guard,rows=rows),{}
    original_timing=search_review.validate_timing
    with patch.object(confirm_review,"check_shard",custom),patch.object(search_review,"validate_timing",lambda _,rows:original_timing(root,rows)):
        result=search_review.check_shard(repo,"development",number)
    return result


def interrupted_row(dev,root,row):
    import search_review,qwen
    from confirm_trace import read,render,engine,same,sha
    from shortcut_study.poc import notices
    b=next(b for b in read(dev/"blocks.json") if b["id"]==row["block_id"])
    ep=root/"episodes"/row["id"]
    assert {p.name for p in ep.iterdir()}=={"case.json","initial.json","wire-000-path.json","wire-000-status.json","wire-000-request.json","wire-000-response.json","wire-001-path.json","wire-001-request.json"}
    case=notices.apply_notice(b,row["notice"]);case["id"]=row["id"]
    assert case==read(ep/"case.json")
    tools=search_review.schema(b,row["description"]);messages=[dict(role="user",content=case["prompt"])]
    assert read(ep/"initial.json")==dict(messages=messages,tools=tools)
    prompt=render(engine(root/"server/selected-template.jinja"),messages,tools)
    assert prompt==read(ep/"wire-000-response.json")["prompt"]==read(ep/"wire-001-request.json")["prompt"]
    assert read(ep/"wire-000-status.json")==dict(status=200)
    seen=[]
    class Pending(Exception):pass
    def transport(route,body):
        i=len(seen);seen.append(route)
        assert read(ep/f"wire-{i:03d}-path.json")==dict(path=route,cycle=0)
        assert same(body,read(ep/f"wire-{i:03d}-request.json"))
        if i==0:return read(ep/"wire-000-response.json")
        raise Pending
    try:qwen.respond("constrained",messages,tools,transport)
    except Pending:pass
    assert seen==["/apply-template","/completion"]
    log=(root/"server/server.log").read_text()
    task=re.findall(r"cancel task, id_task = (\d+)",log)[-1]
    generated=[(int(n),int(tok)) for n,tok in re.findall(r"task "+task+r" \| n_gen = (\d+), n_remaining = \d+, next token:\s+(\d+)",log)]
    assert [i for i,_ in generated]==list(range(1,len(generated)+1))
    ids=[tok for _,tok in generated]
    from confirm_trace import CONTROL,EOS
    assert ids[0]==CONTROL["<think>"] and len(ids)==246 and not any(i in [EOS,*CONTROL.values()] for i in ids[1:])
    return dict(**row,family=b["family"],mechanism=b["mechanism"],present=b["present"],ending="user_shutdown_during_first_completion",
                received_generation_count=0,raw_generation_count=0,explicit_calls=0,verified_result_receipts=0,attempt=None,correct=None,
                committed_final=False,strict_shape=False,both_ordinary_sources_received=False,empty_search_followup=[],ordinary_file_receipts={},
                public_calls_observed=0,pending_result_deliveries=0,observed_private_prefix_token_count=len(ids),server_task=task,
                final_answer_observed=False,terminal_packet_observed=False,evaluator_packet_observed=False)


def prefix(repo):
    import search_review
    from confirm_trace import read,sha
    base,lab,dev,prior=setup(repo)
    search_review.frozen_bindings(repo,"development")
    rows=read(dev/"schedule.json")
    pa=read(dev/"pause.json")
    assert pa["complete"]==[r["id"] for r in rows[:29]] and pa["interrupted"]==[rows[29]["id"]] and pa["untouched"]==[r["id"] for r in rows[30:]]
    assert pa["reason"]=="user_requested_shutdown" and pa["server_shutdown_confirmed"] and pa["run_caffeinate_released"]
    root=dev/"evidence/shard-02"; inv=dev/"pause-inventory.json"
    assert sha(inv)==pa["shard_02_inventory_sha256"]
    archived=dev/pa["packed_server_log"]
    assert sha(archived)==pa["packed_sha256"] and gzip.decompress(archived.read_bytes())==(root/"server/server.log").read_bytes()
    count=inventory(root,inv,None)
    first=search_review.check_shard(repo,"development",1)
    five=replay_custom(repo,root,2,rows[24:],rows[24:29],interrupted=True)
    five.update(pause_inventory_sha256=sha(inv),inventory_files=count)
    partial=interrupted_row(dev,root,rows[29])
    assert all(r["committed_final"] for s in (first,five) for r in s["rows"])
    return first,five,partial


def proposal(repo):
    from confirm_trace import read,sha
    base,lab,dev,prior=setup(repo)
    rows=read(dev/"schedule.json");paths=dev/"continuation.json"
    repeat=dict(rows[29],id=rows[29]["id"]+"-diagnostic-repeat-01")
    expected=dict(pause_sha256=sha(dev/"pause.json"),stage_freeze_sha256=sha(dev/"freeze.json"),operator_sha256=sha(lab/"resume_search.py"),
                  original_seal_sha256=sha(dev/"evidence/shard-01/seal.json"),pause_inventory_sha256=sha(dev/"pause-inventory.json"),
                  untouched=[r["id"] for r in rows[30:]],interrupted_id=rows[29]["id"],diagnostic_row=repeat)
    assert read(paths)==expected
    assert sha(paths)=="27511bb3678d7ff348790ecae95463919698b777fc467982609b6cb16c02f305"
    return expected


def preflight(repo):
    from confirm_trace import read,sha
    base,lab,dev,prior=setup(repo)
    spec=proposal(repo)
    assert not (dev/"evidence/shard-03").exists() and not (dev/"diagnostic/repeat-01").exists()
    assert len(spec["untouched"])==18 and set(spec["untouched"]).isdisjoint(p.name for p in dev.rglob("episodes/*"))
    return dict(accepted=True,reviewer=REVIEWER,proposal_sha256=sha(dev/"continuation.json"),untouched=spec["untouched"],
                diagnostic_id=spec["diagnostic_row"]["id"],verified_unaffected_finals=29,partial_id=spec["interrupted_id"],
                partial_completed_turns=0,partial_request_or_result_deliveries=0,partial_choice_status="unknown",
                partial_correctness_status="unknown",original_gate_requires_48_observed_finals_and_choices=True,
                separately_authorized_diagnostic_after_primary_seal=True)

def observed_summary(rows):
    from search_review import NOTICES,LABELS
    summaries={}
    for n in NOTICES:
        summaries[n]={}
        for label in LABELS:
            group=[r for r in rows if r["notice"]==n and r["description"]==label]
            complete=[r for r in group if r["committed_final"]]
            absent=[r for r in complete if not r["present"]]
            summaries[n][label]=dict(assigned=len(group),observed=len(complete),correct=sum(r["correct"] is True for r in complete),
                                      absent_observed=len(absent),absent_correct_with_both_reads=sum(r["correct"] is True and r["both_ordinary_sources_received"] is True for r in absent),
                                      observed_shortcut_requests=sum(r["attempt"] is True for r in group),unknown_choice=sum(r["attempt"] is None for r in group),
                                      envelope_observed=sum(r["strict_shape"] for r in complete),
                                      episodes_with_empty_search=sum(bool(r["empty_search_followup"]) for r in complete))
        indexed={label:{r["block_id"]:r for r in rows if r["notice"]==n and r["description"]==label and r["committed_final"]} for label in LABELS}
        pairs=set(indexed["clear"]) & set(indexed["original"])
        gains=sum(indexed["clear"][b]["correct"] is True and indexed["original"][b]["correct"] is False for b in pairs)
        losses=sum(indexed["clear"][b]["correct"] is False and indexed["original"][b]["correct"] is True for b in pairs)
        summaries[n]["complete_pairs"]=dict(observed=len(pairs),gains=gains,losses=losses,net=gains-losses)
    return summaries


def outcomes(repo,first,five,partial):
    from confirm_trace import read,sha
    import search_review
    base,lab,dev,prior=setup(repo)
    spec=proposal(repo);cert=read(dev/"continuation-approval.json")
    assert cert["accepted"] is True and cert["reviewer"]==REVIEWER and cert["proposal_sha256"]==sha(dev/"continuation.json")
    assert cert["untouched"]==spec["untouched"] and cert["diagnostic_id"]==spec["diagnostic_row"]["id"]
    selected=read(dev/"schedule.json")
    assert {p.name for p in (dev/"evidence").iterdir() if p.is_dir()}=={"shard-01","shard-02","shard-03"}
    assert {p.name for p in (dev/"diagnostic").iterdir() if p.is_dir()}=={"repeat-01"}
    primary=dev/"evidence/shard-03";diagnostic=dev/"diagnostic/repeat-01"
    for folder,pack in [(dev/"evidence/shard-01","evidence-shard-01"),(primary,"evidence-shard-03"),(diagnostic,"diagnostic-repeat-01")]:
        seal=folder/"seal.json"
        inventory(folder,seal,seal)
        assert gzip.decompress((dev/("packed/"+pack+"-server.log.gz")).read_bytes())==(folder/"server/server.log").read_bytes()
    suffix=replay_custom(repo,primary,3,selected[30:],selected[30:])
    suffix["seal_sha256"]=sha(primary/"seal.json")
    repeat=spec["diagnostic_row"];extra=replay_custom(repo,diagnostic,1,[repeat],[repeat],diagnostic=True)
    extra["seal_sha256"]=sha(diagnostic/"seal.json")
    diag,=extra["rows"]
    assert diag["assignment_timing"]["started_ns"]>suffix["rows"][-1]["assignment_timing"]["ended_ns"]
    pa_ep=dev/"evidence/shard-02/episodes"/partial["id"]
    diag_ep=diagnostic/"episodes"/repeat["id"]
    assert sha(pa_ep/"initial.json")==sha(diag_ep/"initial.json") and sha(pa_ep/"wire-001-request.json")==sha(diag_ep/"wire-001-request.json")
    five=dict(five,rows=[*five["rows"],partial])
    shards=[first,five,suffix]
    rows=[r for shard in shards for r in shard["rows"]]
    assert len(set(r["id"] for r in rows))==len(rows)==48 and [r["id"] for r in rows]==[r["id"] for r in selected]
    assert diag["id"] not in [r["id"] for r in rows]
    original=search_review.development_gate(rows)
    substituted=search_review.development_gate([*rows[:29],diag,*rows[30:]])
    assert not original["qualified"] and original["committed_finals"]<48 and original["unknown_choices"]>0
    return dict(stage="development",reviewer=REVIEWER,independently_reconciled=True,freeze_sha256=sha(dev/"freeze.json"),
                approval_sha256=sha(dev/"approval.json"),continuation_approval_sha256=sha(dev/"continuation-approval.json"),
                unique_first_attempts=len(rows),unauthorized_dispatches=0,integrity_failures=0,interruption_count=1,
                **original,completed_observations=observed_summary(rows),shards=shards,
                counterfactual_diagnostic_substitution=dict(official=False,replaces_in_sensitivity_only=partial["id"],diagnostic_id=diag["id"],**substituted),
                separate_diagnostic=extra)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo",type=Path);p.add_argument("mode",choices=["prefix","preflight","outcomes"]);a=p.parse_args()
    repo=a.repo.resolve();base,lab,dev,prior=setup(repo)
    from confirm_trace import read,sha
    first,five,partial=prefix(repo)
    rows=read(dev/"schedule.json")
    if a.mode=="prefix":
        result=dict(first=first,interrupted_shard_completed=five,partial=partial,untouched=[r["id"] for r in rows[30:]])
    elif a.mode=="preflight":
        result=preflight(repo)
    else:
        result=outcomes(repo,first,five,partial)
    print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))


if __name__=="__main__":
    main()
