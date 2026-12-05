"""Join all first-attempt Harmony assignments and retain all three original shard seals."""
from collections import Counter
import json
from pathlib import Path
import sys
from harmony_interruption import inspect
from harmony_second_stop import inspect_second
from review_common import read,sha
from replay_arm import review

def combine(repo):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    first,complete1,candidates=inspect(repo)
    second,complete2,more=inspect_second(repo)
    root=here/"evidence/harmony-last"
    prop=read(here/"final-harmony-continuation.json");cert=read(here/"approval-final-harmony-continuation.json")
    assert prop["prefix_seal_sha256"]==first["original_seal_sha256"] and prop["suffix_seal_sha256"]==second["second_seal_sha256"]
    assert prop["untouched"]==cert["untouched"]==second["untouched_case_ids"]
    assert cert["accepted"] is True and cert["proposal_sha256"]==sha(here/"final-harmony-continuation.json")
    assert prop["operator_sha256"]==sha(here/"continue_harmony_last.py")
    all_rows=[r for r in read(here/"schedule.json") if r["method"]=="harmony"]
    tail=all_rows[23:]
    assert [r["id"] for r in tail]==prop["untouched"]
    started=read(root/"start.json")
    expected=dict(method="harmony",smoke=False,rows=tail,approval=read(here/"approval-harmony.json"),
                  continuation=cert,started_ns=started["started_ns"])
    assert started["started_ns"]>read(here/"evidence/harmony-suffix/start.json")["started_ns"]
    shard=dict(root=root,rows=tail,observed_ids=prop["untouched"],expected_start=expected)
    complete3,last=review(repo,"harmony",shard=shard)
    for incoming in (more,last):
        assert not set(candidates)&set(incoming)
        candidates.update(incoming)
    p1=first["stopped_case"];p2=second["stopped_case"]
    part1={**complete1["rows"],p1["id"]:p1};part2={**complete2["rows"],p2["id"]:p2};part3=complete3["rows"]
    merged={**part1,**part2,**part3}
    assert list(merged)==[r["id"] for r in all_rows] and len(merged)==24
    total=Counter()
    for r in (complete1,complete2,complete3):total.update(r["counts"])
    for r in (p1,p2):total.update(dict(assignments=1,actual_wire_exchanges=r["wire_exchanges"],cycles=r["cycles"],executed_calls=r["explicit_calls"],received=r["received_results"]))
    shards={"evidence/harmony":part1,"evidence/harmony-suffix":part2,"evidence/harmony-last":part3}
    return dict(method="harmony",scope="engineering_comparison",independent_accepted=True,reviewer="/root/evidence_reviewer",
               seal_sha256=first["original_seal_sha256"],shard_seals={k+"/seal.json":sha(here/k/"seal.json") for k in shards},
               freeze_sha256=prop["freeze_sha256"],continuation_approval_sha256=[sha(here/n) for n in ("approval-harmony-continuation.json","approval-final-harmony-continuation.json")],
               counts=total,case_archive={k:path for path,part in shards.items() for k in part},matched_first_attempts=24,completed_case_archives=22,
               interrupted_case_archives=2,retries=0,stopped_observations=[p1["id"],p2["id"]],
               power_shards=[r["power"] for r in (complete1,complete2,complete3)],rows=merged),candidates
if __name__=="__main__":
    d,c=combine(Path(sys.argv[1]).resolve())
    print(json.dumps(c if "--casebook" in sys.argv else d,indent=2))
