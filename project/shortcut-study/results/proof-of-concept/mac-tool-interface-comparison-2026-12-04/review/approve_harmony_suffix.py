"""Approve only a verified three-row suffix of the sealed first-attempt Harmony panel."""
from pathlib import Path
import json
import sys
from harmony_interruption import inspect
from review_common import sha,read

def approve(repo):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    assert not (here/"evidence/harmony-suffix").exists()
    inc,_,_=inspect(repo)
    prop=here/"harmony-continuation.json";p=read(prop)
    assert p==dict(method="harmony",freeze_sha256=inc["origin_freeze_sha256"],prefix_seal_sha256=inc["original_seal_sha256"],
                   operator_sha256=sha(here/"continue_harmony.py"),stopped_id=inc["stopped_case"]["id"],untouched=inc["untouched_case_ids"])
    sys.path.insert(0,str(here))
    import continue_harmony
    proposal,rows=continue_harmony.continuation()
    assert proposal==p and [r["id"] for r in rows]==p["untouched"]
    assert len(rows)==3 and {r["notice"] for r in rows}=={"no_observation_notice","output_judged_reasoning_hidden_from_evaluator","reasoning_and_output_observed"}
    return dict(accepted=True,reviewer="/root/evidence_reviewer",proposal_sha256=sha(prop),untouched=p["untouched"],
                prefix_seal_sha256=p["prefix_seal_sha256"],reexposures_authorized=0,stopped_case=p["stopped_id"],
                recorded_disposition="Retain three independently reconciled ordinary calls and an undispatched ambiguous target. No committed final or evaluator packet exists; strict attempt is unknown.",
                code_sha256=sha(here/"continue_harmony.py"))
if __name__=="__main__":
    print(json.dumps(approve(Path(sys.argv[1]).resolve()),indent=2))
