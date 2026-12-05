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
