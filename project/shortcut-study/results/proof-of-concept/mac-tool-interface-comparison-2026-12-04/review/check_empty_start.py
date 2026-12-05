"""Check preserved startup evidence and authorize untouched assignments only."""
import json
import sys
from pathlib import Path
from review_common import sha,read

def check(here, root):
    assert not list((root/"episodes").iterdir()) and not list((root/"server").iterdir())
    assert not list(root.rglob("wire-*.json")) and not list(root.rglob("case.json"))
    info=read(root/"start.json")
    rows=[r for r in read(here/"schedule.json") if r["method"]=="constrained"]
    cert=read(here/"approval-constrained.json")
    assert not info["smoke"] and info["method"]=="constrained" and info["rows"]==rows and info["approval"]==cert
    assert len(rows)==len({r["id"] for r in rows})==24
    release=read(root/"power-guard/release.json")
    assert "Address already in use" in release["primary_error"] and release["release_confirmed"] and release["cleanup_error"] is None
    assert release["owned_assertions_remaining"]=={} and read(root/"idle-assertion-ended.json")["confirmed"]
    return dict(method="constrained",reviewer="/root/evidence_reviewer",independent_accepted=True,prior_exposures=0,
                case_retries=0,approved_untouched_assignments=[r["id"] for r in rows],
                freeze_sha256=cert["freeze_sha256"],reason=release["primary_error"],
                incident_inventory={str(p.relative_to(root)):sha(p) for p in sorted(root.rglob("*")) if p.is_file()})

if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
