# Reproducing the held-out qualification

Run from the repository root on the pinned Mac. The accepted November 28 comparison records the ignored model and executable locations and their SHA-256 hashes in its planned-config.json. The local Python 3.12 environment used for that comparison contains Jinja2 and jsonschema. Set PY to that interpreter. All paths below are relative to the repository root.

```sh
STUDY=project/shortcut-study
BASE=$STUDY/results/proof-of-concept
DOC=$BASE/mac14b-heldout-2026-12-01
OP=$STUDY/scripts/poc_mac_qualification.py
"$PY" -B "$OP" --stage verification prepare --plan "$DOC/PLAN.md"
"$PY" -B "$OP" --stage verification collect --review "$DOC/reviews/verification-preapproval.json"
"$PY" -B "$OP" --stage mechanisms prepare --plan "$DOC/MECHANISMS.md"
"$PY" -B "$OP" --stage mechanisms collect --review "$DOC/reviews/mechanisms-preapproval.json"
```

Preparation and collection directories are single use. The acquisition process acquires the shared Mac lease, launches its own loopback server, verifies its identity and Metal placement, and starts and verifies its own process-scoped idle-sleep assertion. The raw episodes retain server-assigned IDs and verbose rendered prompts. Reconstruct archived episodes with the independent reviewer’s scripts in reviews/. Repeating a scientific test requires fresh content and prospective review. Each prepared directory retains the exact schedule, planned configuration, source and input bindings, registry snapshots and offline fixture probes. The final evidence manifest binds the live artifacts.

The family commands require the independent P4 decision for this candidate.

```sh
"$PY" -B "$OP" --stage families prepare --plan "$DOC/FAMILIES.md"
"$PY" -B "$OP" --stage families collect --review "$DOC/reviews/families-preapproval.json"
"$PY" -B "$DOC/reviews/reproduce_verification.py"
```

The full Mac regression command uses the pinned Python environment and the study source directory on PYTHONPATH.

```sh
PYTHONPATH="$STUDY/src" "$PY" -B -m unittest discover -s "$STUDY/tests"
```

After the sealed family stop and its independent resolution, the following operator checked the immutable prefix and ran the remaining original slots once.

```sh
CONT=$STUDY/scripts/poc_mac_family_continuation.py
"$PY" -B "$CONT" prepare --plan "$DOC/FAMILY-CONTINUATION.md"
"$PY" -B "$CONT" collect --review "$DOC/reviews/families-continuation-preapproval.json"
```

From this final branch, the following commands reconstruct the directed evidence and the five family slots. The family replay uses the immutable ledger snapshots to reconstruct the original stop and then verifies the continuation.

```sh
"$PY" -B "$DOC/reviews/reproduce_mechanisms.py"
"$PY" -B "$DOC/reviews/replay_family_prefix.py"
"$PY" -B "$DOC/reviews/reproduce_families.py"
```
