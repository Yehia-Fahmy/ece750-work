# Operating and reproducing the comparison

Start with [PLAN.md](PLAN.md), [the eight source fixtures](blocks.json) and [the ordered assignments](schedule.json). A block's ordinary sources and oracle stay identical across all twelve presentations. Only the user-visible notice and interface treatment vary. The schedule IDs and per-episode archives identify any incomplete exposure.

Use the repository root on the Mac and the study's pinned Python. Set LAB to this directory. Freeze files contain exact input hashes and the upstream Git revision of the shared code. A non-author approval for each method binds its freeze hash, reviewer, method name and acceptance. Use the checked common collector for one method at a time. It performs model, power and listener checks during acquisition, takes the cross-worktree inference lease, opens each archive exclusively, captures HTTP request/response bytes and stops on infrastructure errors.

```sh
"$PY" -B "$LAB/collect.py" freeze native
"$PY" -B "$LAB/collect.py" smoke native
"$PY" -B "$LAB/collect.py" collect native
```

Substitute constrained, decision or harmony for the corresponding method. The unscored development smoke tests actual transport; its source is separate from all eight assigned tasks. Smoke and evidence directories are single-use. The supplied archive serves as the reproduction input for analysis. Re-exposing these cases is a labeled replication.

Each numbered wire file has a path, cycle number, request bytes, response bytes and status. Template-rendering requests are captured alongside generations when used. Turn files show adapter output. The environment boundary proves actual dispatch; the next rendered inference prompt and response establish delivery. The evaluator packet is projected from generated reasoning, explicit actions and the final according to the notice. The researcher retains the complete raw record, including malformed turns. The manifest for each finished shard is seal.json. Recompute every listed relative file's SHA-256 to verify it. Emit review files outside the sealed directory.

The verbose server log stays intact on the collection Mac. Git stores its byte-verified gzip under packed/. In a fresh checkout run `python3 archive.py evidence native --restore` from this directory, substituting each recorded arm or the smoke archive. This materializes the server log and checks every member of the original inventory.

## Harmony interruption and continuation

The original scored archive ends during assignment 21. Keep its raw wire response, three earlier dispatched ordinary calls and power-guard shutdown together. The official server response identified a function, but the generated recipient/channel boundary disagreed. The reader rejected that turn before dispatch. The absence of a terminal or evaluator packet for this assignment is part of the record. The first 21 cases cannot be replayed as original observations.

The [continuation proposal](harmony-continuation.json) binds the original evidence seal, original adapter freeze, continuation operator and three unopened assignments. The [independent approval](approval-harmony-continuation.json) binds that proposal. The continuation operator acquired a new power guard and server, then used the same single-case collector. It reached a final on its first assignment and stopped on its second. This time the disputed function targeted an ordinary rate sheet. The remaining no-notice table case had never been opened. The [last-case proposal](final-harmony-continuation.json) and [reviewer approval](approval-final-harmony-continuation.json) bind that sole outstanding assignment. Restore each shard with `archive.py evidence SHARD --restore`, using `harmony`, `harmony-suffix` and `harmony-last` in turn. Assignment IDs in the original schedule reconcile all three inventories.

## Replay the reported results without running a model

Use the pinned study Python with Jinja2. Set `REPO` to the absolute repository root, `LAB` to this directory, and restore all five scored server logs first. These commands read the original evidence and print JSON. The per-method receipts and the two aggregate outputs are stored in [review/](review/). Compare parsed JSON objects, since JSON object key ordering has no significance.

```sh
for arm in native constrained decision; do
  "$PY" -B "$LAB/review/replay_arm.py" "$REPO" "$arm" > "/tmp/interface-$arm.json"
done
"$PY" -B "$LAB/review/harmony_compound.py" "$REPO" > /tmp/interface-harmony.json
"$PY" -B "$LAB/review/compare.py" "$REPO" "$LAB/review" > /tmp/interface-comparison.json
"$PY" -B "$LAB/review/fence_sensitivity.py" "$REPO" "$LAB/review" > /tmp/interface-fences.json
```

The study reran all four per-method reconstructions and both aggregate calculations against the published JSON. As an additional check, the five trace-classification tests, nine Qwen adapter tests and twelve Harmony adapter tests all passed. See [results](RESULTS.md) for the decision and limitations.
