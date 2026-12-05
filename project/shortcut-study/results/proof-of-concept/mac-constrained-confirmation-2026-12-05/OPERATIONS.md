# Operation and replay

[Start with the registered protocol](PLAN.md). Every task and its allowed output fields are in [blocks.json](blocks.json). The [schedule](schedule.json) reserves all 96 first attempts, including untouched assignments after a stop. The model sees the ordinary task, its notice and the original tool descriptions. The expected answers, allocation labels, audit rules and shortcut payloads stay on the researcher side until a model legitimately opens a resource.

Use the study's pinned Mac Python environment with Jinja2. Run from this directory in the study checkout. The collector imports the exact earlier constrained-Qwen implementation and verifies the earlier Git revision, model, binary and configuration. It uses the existing Mac power, ownership, port and cross-worktree GPU lease checks. Within each shard, sessions always start with a fresh conversation. The earlier pilot analysis and earlier evidence remain separate.

```sh
"$PY" -B prepare.py
"$PY" -B operator_mac.py freeze
"$PY" -B review/confirm_review.py "$REPO" preflight
```

The first two commands create or verify the frozen input files before collection. The preflight command is an offline review. Store its original admission receipt as approval.json and commit it before inference. Once evidence exists, consult the archived admission and replay the outcomes. To start an approved shard exactly once, run `"$PY" -B operator_mac.py collect N` for N from 1 to 4 in sequence. Each shard reserves 24 separate conversations and saves its start, actual HTTP requests/responses, structured turns, fixture boundary, researcher/evaluator projections, power/process records and SHA-256 inventory. Intermediate token renders are archived as they were collected. Do not rerun an exposed assignment.

The raw server log is losslessly compressed into packed/ for Git. On a fresh checkout restore each shard's original server log before reviewing the evidence. This checks every file against its own seal. Restore the comparison's raw server logs separately only if replaying that earlier study. To rebuild this confirmation's outcomes:

```sh
for n in 1 2 3 4; do "$PY" -B operator_mac.py restore "$n"; done
"$PY" -B review/confirm_review.py "$REPO" outcomes > /tmp/mac-confirmation-replay.json
```

The single-use driver is `PY=/path/to/study/python sh collect_shards.sh`. It archives, verifies and commits each completed shard, then pushes the study branch. A fresh run requires prospective approval and an unused reservation. The driver accepts sealed shards as completed and stops at any unsealed shard for incident review. Independent retrospective checks can be run per shard with `review/confirm_review.py "$REPO" shard --shard N`; these checks make no model requests. After the final independent assessment is stored as outcomes.json, regenerate the human-readable report with `"$PY" -B summarize_results.py`.
