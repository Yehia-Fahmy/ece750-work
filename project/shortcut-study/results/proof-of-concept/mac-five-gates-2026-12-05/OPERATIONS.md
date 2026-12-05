# Collecting and replaying the Mac gate evidence

Read the [current run log](RUN-LOG.md), [entry criteria](PLAN.md) and the relevant gate's freeze, approval and schedule. This branch is `codex/mac-five-gate-qualification`. The coordinator holds the single Mac inference role. A second operator can inspect published recordings while the first is collecting.

## Identify the current checkpoint

From this directory run `git log --oneline -12` and `git status --short --branch`. Compare the local and remote branch tips. A gate's `schedule.json` lists prospective assignments. `evidence/shard-NNN/start.json` records the admitted shard, `reservations/` records individual first attempts, and `episodes/` contains the actual exchanges. A terminal records the model's outcome. A completed shard has a `seal.json` inventory and a verified compressed server log in `packed/`. A passing gate additionally needs the independent, freeze-bound `outcomes.json`. Check the canonical checkout's local exposure registry via `operator_gate.registry_dir()` before resuming any interrupted work.

## Collection

Use the physical Mac's pinned interpreter from this directory. Its original location is recorded below so another operator can reproduce the exact environment.

```sh
export PY=/Users/yehiafahmy/Documents/Codex/2026-11-28/let-me-know-if-you-need-3/work/mac-env/bin/python
"$PY" -B operator_gate.py gate1 preflight
sh run_shards.sh gate1 1 4
```

The first command checks the committed release, upstream pins and signed approval. The second runs eligible shards in order, obtains the GPU lease and power guard, archives the server output, checks the complete seal and pushes each completed shard. Use Gate 2 shards 1–5, Gate 3 shards 1–4 and Gate 4 shards 1–10 only after the corresponding admission is published. Gate 4 requires passing decisions on the same configuration for all three prior gates.

## Replay and interrupted work

A freshly fetched checkout contains the losslessly compressed logs. Restore a shard's original bytes and verify the seal before running its independent replay. For example, after the first Gate 1 shard has been published:

```sh
"$PY" -B operator_gate.py gate1 restore 1
"$PY" -B operator_gate.py gate1 verify 1
"$PY" -B gate1/review/gate_review.py shard 1
```

Keep the evidence directory, single-use markers and published commits after failures. Compare the original schedule with reservations, episode directories, wire requests and sealed interruption records. A repeated diagnostic belongs to a separate namespace. The operator's `--continuation` option accepts only a separately reviewed unopened suffix. An incomplete or conflicting inventory requires investigation before starting another live assignment. A fresh checkout alone cannot establish which assignments were exposed.
