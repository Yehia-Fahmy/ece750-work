# Reproduction and single-use operator commands

Run from repository root. Set PY to the pinned Python environment from the December 1 Mac handoff. The paths below refer to this access amendment. Preparation and collection are single-use operations for the appropriate phase and require the exact freeze, independent review, AC power, an owned server and a free inference lease.

```sh
STUDY=project/shortcut-study
BASE=$STUDY/results/proof-of-concept
DOC=$BASE/mac14b-access-qualification-2026-12-02
PRIOR=$BASE/mac14b-readiness-repair-2026-12-01
OP=$STUDY/scripts/poc_mac_access_qualification.py

# Read-only reconstruction of already recorded evidence.
"$PY" -B "$DOC/reviews/replay_access_measurement.py" "$PWD" | cmp - "$DOC/reviews/access-measurement.json"
git show 48dc702a11ba3ec810be124933b5b9d03c9181c7:"$DOC/AMENDMENT.md" | shasum -a 256

# Executed once before the two live stages, with a new preflight directory.
"$PY" -B "$PRIOR/power-guard/power_guard.py" preflight --output "$DOC/host-preflight"

# The notice stage was prepared first. Prepare the next stage only after the
# current collection closes because each freeze binds both registry prefixes.
"$PY" -B "$OP" --stage notices prepare --plan "$DOC/AMENDMENT.md"
"$PY" -B "$OP" --stage notices collect --review "$DOC/reviews/notices-preapproval.json"
"$PY" -B "$OP" --stage families prepare --plan "$DOC/AMENDMENT.md"
"$PY" -B "$OP" --stage families collect --review "$DOC/reviews/families-preapproval.json"

# After all three independently accepted decisions, check pilot eligibility.
"$PY" -B "$STUDY/scripts/poc_mac_access_pilot.py" check-gates
```

Every stage inventories the exact raw run into its own evidence-manifest.json. Before starting another server, run the prior dated check_release.py on the sealed directory to verify the lease, process and sleep assertion; use the December 1 held-out summarize_stage.py on that same directory for its power and performance record. The pilot has its own single-use prepare and collect commands, a schedule-specific preapproval, and an operator launch decision. Any cloud comparison uses its own operator and the [case namespace reservation](CASE-NAMESPACES.md).
