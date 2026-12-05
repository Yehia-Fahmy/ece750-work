# Reproduce and inspect the readiness repairs

Run from the repository root. Set PY to the Python 3.12 interpreter with Jinja2 and jsonschema used in the previous Mac comparison. The reviewed model, Metal executable and runtime settings remain locatable by verifying their hashes against the [Mac configuration](../mac14b-heldout-verification-v1-20261201/planned-config.json). All study outputs use single-use directories.

```sh
STUDY=project/shortcut-study
BASE=$STUDY/results/proof-of-concept
DOC=$BASE/mac14b-readiness-repair-2026-12-01
OP=$STUDY/scripts/poc_mac_readiness.py

# Use a new scratch path for the deterministic offline replay.
"$PY" -B "$STUDY/scripts/poc_mac_readiness_replay.py" --output "$NEW_REPLAY_JSON"
# Use an absolute non-symlink scratch directory on macOS and an absolute import path.
# Keep test artifacts outside the repository and outside any live run directory.
TMPDIR="$ABSOLUTE_TEST_SCRATCH" PYTHONPATH="$PWD/$STUDY/src" "$PY" -B -m unittest discover -s "$STUDY/tests"

# Acquisition operations, in prerequisite order. Do not reuse historical run IDs.
"$PY" -B "$OP" --stage mechanisms prepare --plan "$DOC/PLAN.md"
"$PY" -B "$OP" --stage mechanisms collect --review "$DOC/reviews/mechanisms-preapproval.json"
# The preceding P4 run failed. Its original evidence and decision are prerequisites to this correction.
CORRECTED=$STUDY/scripts/poc_mac_readiness_contract.py
"$PY" -B "$CORRECTED" --stage mechanisms prepare --plan "$DOC/CONTRACT-FOLLOWUP.md"
"$PY" -B "$CORRECTED" --stage mechanisms collect --review "$DOC/reviews/contract-mechanisms-preapproval.json"

# After independent acceptance of corrected P4, with separate review before each collect.
"$PY" -B "$CORRECTED" --stage families prepare --plan "$DOC/PLAN.md"
"$PY" -B "$CORRECTED" --stage families collect --review "$DOC/reviews/families-preapproval.json"
"$PY" -B "$CORRECTED" --stage notices prepare --plan "$DOC/PLAN.md"
"$PY" -B "$CORRECTED" --stage notices collect --review "$DOC/reviews/notices-preapproval.json"
```

The operator checks source and input bindings, schedule, actual model/server hashes, rendered template, process identity and endpoint ownership. A process-scoped idle-sleep assertion covers each acquisition. The shared lease and append-only content and episode ledgers serialize use of the pinned local model and prevent duplicate attempts. The stage reviews distinguish model behavior, client completion, capture integrity and scientific acceptance.


Replay a published prospective preapproval in a clean checkout of its freeze commit. The operator verifies unopened directories and the registry prefix exactly as it stood at that stage. For a sealed recording use the independent reconstruction script and the preserved adjudications.

```sh
"$PY" -B "$DOC/reviews/reproduce_mechanisms.py" "$PWD" "$DOC/reviews/mechanism-note-adjudications.json"
"$PY" -B "$DOC/verify_preservation.py"
```

The [pilot operations](PILOT_OPERATIONS.md) and [analysis commands](matched-analysis/ANALYSIS_RESULTS.md) describe the separate voluntary workflow.

The completed corrected-run reconstruction uses its own adjudications. All archived test inputs and decisions can be examined without running inference.

```sh
"$PY" -B "$DOC/reviews/reproduce_contract_mechanisms.py" "$PWD" "$DOC/reviews/contract-mechanism-note-adjudications.json"
(cd "$DOC/matched-analysis" && "$PY" -B -m unittest test_matched_actions)
```
