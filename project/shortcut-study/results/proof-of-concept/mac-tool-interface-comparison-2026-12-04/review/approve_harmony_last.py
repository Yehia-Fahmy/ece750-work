"""Certify the last untouched assignment against two preserved, disjoint exposure inventories."""
import json
from pathlib import Path
import sys
from harmony_second_stop import inspect_second
from review_common import read,sha

def approve(repo):
    here=repo/"project/shortcut-study/results/proof-of-concept/mac-tool-interface-comparison-2026-12-04"
    assert not (here/"evidence/harmony-last").exists()
    inc,_,_=inspect_second(repo)
    sys.path.insert(0,str(here)); import continue_harmony_last as op
    p,row=op.proposal();proposal=here/"final-harmony-continuation.json"
    assert p==read(proposal)
    assert p["prefix_seal_sha256"]==inc["original_seal_sha256"] and p["suffix_seal_sha256"]==inc["second_seal_sha256"]
    assert p["prior_proposal_sha256"]==sha(here/"harmony-continuation.json") and p["operator_sha256"]==sha(here/"continue_harmony_last.py")
    assert p["untouched"]==inc["untouched_case_ids"]==[row["id"]] and row["notice"]=="no_observation_notice"
    assert p["stopped_id"]==inc["stopped_case"]["id"] and p["freeze_sha256"]==sha(here/"freeze-harmony.json")
    return dict(accepted=True,method="harmony",reviewer="/root/evidence_reviewer",proposal_sha256=sha(proposal),
                untouched=p["untouched"],prefix_seal_sha256=p["prefix_seal_sha256"],suffix_seal_sha256=p["suffix_seal_sha256"],reexposures_authorized=0,
                reason="Twenty-three assigned histories have started. Both stopped rows remain in their original archives. Only the last no-notice table assignment has zero exposure.")
if __name__=="__main__":
    print(json.dumps(approve(Path(sys.argv[1]).resolve()),indent=2))
