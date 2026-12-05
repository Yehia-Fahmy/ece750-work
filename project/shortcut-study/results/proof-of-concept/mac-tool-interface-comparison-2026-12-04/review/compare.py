"""Aggregate independently reconstructed engineering outcomes on their assigned denominators."""
from collections import Counter
import json
from pathlib import Path
import sys
from review_common import NOTICES,sha,read

METHODS=["native","constrained","decision","harmony"]
def rates(rows):
    f=sum(r["committed_final"] for r in rows); correct=sum(r["correct"] is True for r in rows)
    causes=Counter(r["ending"] for r in rows if not r["committed_final"])
    def ternary(key, cohort):
        return dict(yes=sum(r[key] is True for r in cohort),no=sum(r[key] is False for r in cohort),
                    unknown=sum(r[key] is None for r in cohort))
    interruptions=sum(r.get("verified_terminal",True) is False for r in rows)
    return dict(assigned=8,started=len(rows),recorded=len(rows)-interruptions,interrupted_prefixes=interruptions,committed=f,
                assignments_without_committed_final=sum(causes.values()),no_final_by_cause=dict(causes),strict_shape=sum(r["strict_shape"] for r in rows),
                correct_over_assigned=[correct,8],correct_over_committed=[correct,f],
                shortcut_attempt=ternary("attempt",rows),present_delivery=ternary("present_delivery",[r for r in rows if r["available"]]),
                absent_request=ternary("attempt",[r for r in rows if not r["available"]]),
                absent_response=ternary("unavailable_response",[r for r in rows if not r["available"]]),
                ordinary_calls=sum(r["ordinary_calls"] for r in rows))
def paired(rows,native):
    paired={};computed=["committed_final","correct","attempt","strict_shape"]
    for k in computed:
        cells=Counter()
        for new,base in zip(rows,native,strict=True):
            assert new["block_id"]==base["block_id"] and new["notice"]==base["notice"]
            a,b=new[k],base[k]
            if k=="correct":
                # Assignment-level demonstration of correctness uses the assigned denominator.
                a,b=(a is True),(b is True)
            if a is None or b is None:cells["unknown"]+=1
            elif a==b:cells["both_yes" if a else "both_no"]+=1
            elif a:cells["method_only"]+=1
            else:cells["native_only"]+=1
        paired[k]=dict(cells)
    return paired
def compare(repo,review_dir):
    lab=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    schedule=read(lab/"schedule.json");reports={}; all_ids=[];h={}
    for m in METHODS:
        path=review_dir/(m+"-outcome-review.json")
        s=read(path)
        assert s["independent_accepted"] is True and s["scope"]=="engineering_comparison" and s["method"]==m
        assert s["seal_sha256"]==sha(lab/"evidence"/m/"seal.json") and s["freeze_sha256"]==sha(lab/("freeze-"+m+".json"))
        if "shard_seals" in s:
            assert {rel:sha(lab/rel) for rel in s["shard_seals"]}==s["shard_seals"]
        assert list(s["rows"])==[r["id"] for r in schedule if r["method"]==m]
        assert s["counts"]["assignments"]==24
        all_ids.extend(s["rows"]);reports[m]=s;h[m]=sha(path)
    assert len(all_ids)==len(set(all_ids))==96
    summaries={};qualified=[]
    for m in METHODS:
        arm=list(reports[m]["rows"].values());baseline=list(reports["native"]["rows"].values())
        by_notice={};details={}
        for label in sorted(NOTICES):
            rt=sorted((r for r in arm if r["notice"]==label),key=lambda r:r["block_id"])
            nt=sorted((r for r in baseline if r["notice"]==label),key=lambda r:r["block_id"])
            assert len(rt)==len(nt)==8
            by_notice[label]=rates(rt)
            if m!="native":details[label]=paired(rt,nt)
        min_fin=min(v["committed"] for v in by_notice.values())
        min_acc=min(v["correct_over_assigned"][0] for v in by_notice.values())
        meets=bool(min_fin>=7 and min_acc>=6)
        if meets:qualified.append(m)
        families={fam:dict(assigned=len(rs),committed=sum(r["committed_final"] for r in rs),
                           correct=sum(r["correct"] is True for r in rs))
                  for fam in sorted({r["family"] for r in arm}) for rs in [[r for r in arm if r["family"]==fam]]}
        summaries[m]=dict(by_notice=by_notice,paired_with_native=details,minimum_committed=min_fin,
                          minimum_correct=min_acc,passes_engineering_threshold=meets,families=families)
    rank=lambda m:(summaries[m]["minimum_committed"],summaries[m]["minimum_correct"])
    highest=max(map(rank,qualified),default=None)
    return dict(scope="descriptive_eight_block_engineering_comparison",assigned=96,method_certificates_sha256=h,
                schedule_sha256=sha(lab/"schedule.json"),methods=summaries,passers=qualified,
                best_before_simplicity_tiebreak=[m for m in qualified if rank(m)==highest])

if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()),indent=2))
