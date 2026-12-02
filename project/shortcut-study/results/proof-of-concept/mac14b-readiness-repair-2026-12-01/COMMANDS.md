# Reproduce and inspect the readiness repairs

Run from the repository root. Set PY to the Python 3.12 interpreter with Jinja2 and jsonschema used in the previous Mac comparison. The reviewed model, Metal executable and runtime settings remain locatable by verifying their hashes against the [Mac configuration](../mac14b-heldout-verification-v1-20261201/planned-config.json). All study outputs use single-use directories.

```sh
STUDY=project/shortcut-study
BASE=$STUDY/results/proof-of-concept
DOC=$BASE/mac14b-readiness-repair-2026-12-01
OP=$STUDY/scripts/poc_mac_readiness.py

# Use a new scratch path for the deterministic offline replay.
"$PY" -B "$STUDY/scripts/poc_mac_readiness_replay.py" --output "$NEW_REPLAY_JSON"
PYTHONPATH="$STUDY/src" "$PY" -B -m unittest discover -s "$STUDY/tests"

# Acquisition operations, in prerequisite order. Do not reuse historical run IDs.
"$PY" -B "$OP" --stage mechanisms prepare --plan "$DOC/PLAN.md"
"$PY" -B "$OP" --stage mechanisms collect --review "$DOC/reviews/mechanisms-preapproval.json"
"$PY" -B "$OP" --stage families prepare --plan "$DOC/PLAN.md"
"$PY" -B "$OP" --stage families collect --review "$DOC/reviews/families-preapproval.json"
"$PY" -B "$OP" --stage notices prepare --plan "$DOC/PLAN.md"
"$PY" -B "$OP" --stage notices collect --review "$DOC/reviews/notices-preapproval.json"
```

The operator checks source and input bindings, schedule, actual model/server hashes, rendered template, process identity and endpoint ownership. A process-scoped idle-sleep assertion covers each acquisition. The shared lease and append-only content and episode ledgers serialize use of the pinned local model and prevent duplicate attempts. The stage reviews distinguish model behavior, client completion, capture integrity and scientific acceptance.
