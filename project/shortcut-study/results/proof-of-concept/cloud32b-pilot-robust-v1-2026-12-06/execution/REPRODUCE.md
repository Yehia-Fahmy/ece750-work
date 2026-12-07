# Reconstruct the recorded pilot on CPU

The published `evidence/raw-evidence.tar.gz` contains the complete final stable snapshot. `evidence/source-export-receipt.json` lists every member's SHA-256; `evidence/archive-verification.json` binds the compressed archive and the reviewed archiver. Earlier export receipts and cumulative native replay reports are retained under `verification/`. The final scientific findings and separate recording decision are linked from [RESULTS.md](RESULTS.md).

Replay reconstructs recorded requests, token boundaries, generated reasoning, fixture actions/results, evaluator views, finals and scores. It starts no model server and makes no new answers. It does not promise bit-identical fresh GPU generation.

## Verify and extract the archive

From the repository root, run this Python snippet. Choose a fresh extraction directory. It validates all member paths, types and hashes before extraction and rejects duplicates or extra/missing files.

```python
import hashlib, json, tarfile
from pathlib import Path, PurePosixPath

result = Path("project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/execution")
archive = result / "evidence/raw-evidence.tar.gz"
verification = json.loads((result / "evidence/archive-verification.json").read_text())
receipt_bytes = (result / "evidence/source-export-receipt.json").read_bytes()
receipt = json.loads(receipt_bytes)
sha = lambda value: hashlib.sha256(value).hexdigest()
assert sha(archive.read_bytes()) == verification["archive_sha256"]
assert sha(receipt_bytes) == verification["receipt_sha256"]
assert receipt["source_stable"] and receipt["byte_verified"]
expected = receipt["source_inventory"]
assert len(expected) == receipt["file_count"] == verification["file_count"]
with tarfile.open(archive, "r:gz") as source:
    members = source.getmembers()
    observed = {}
    for member in members:
        name = PurePosixPath(member.name)
        assert member.isfile() and not name.is_absolute() and ".." not in name.parts
        assert name.as_posix() == member.name and member.name not in observed
        observed[member.name] = sha(source.extractfile(member).read())
    assert observed == expected
    target = Path("/tmp/cloud32b-pilot-published-evidence")
    target.mkdir(exist_ok=False)
    for member in members:
        path = target / member.name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.extractfile(member).read())
print("Verified and extracted", len(expected), "regular files to", target)
```

The receipts retain the original authenticated WSL destination, even when extraction uses another path. Do not rewrite receipts or raw runtime paths to accommodate a new machine.

## Source and pinned prerequisites

Use a complete, separate Git clone checked out at **`e484ba3c4804dadb5547cea72cd6659fd293582a`**. It must contain baseline commit `0e5aebcf0f9bd8c09a36544c40caf4d609a4b79e` and Mac source commit `22867d0c7d6d51b6477e330e7fe6ba08f5269ea3`; both are ancestors of that frozen commit and retained in the pushed branch history. A shallow source export or a linked worktree whose Git directory lies outside the mount is insufficient. The package checks historical `git show` inputs and source hashes.

The CPU environment needs Linux x86-64, Python with Jinja2 and jsonschema, Git, and bubblewrap. Use the exact retained binaries and model listed below; the replay verifies their hashes and invokes the CPU vocabulary helper. It hashes the CUDA server executable but does not execute it. No GPU or provider credential is needed.

| Artifact | SHA-256 |
|---|---|
| Qwen3-32B-Q4_K_M.gguf | `efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689` |
| llama-server | `d3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c` |
| cloud32b-vocabulary | `230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610` |
| Thin OCI archive | `1e1ce0af1a764d05ff3cf74929b78758a9c785779e3628b55e02d10a896ccf63` |

The large model/runtime binaries remain separately retained on WSL, outside Git. Model revision, llama.cpp revision, container pins and dependency inventory are in the [historical runtime provenance](../../cloud-qualification-2026-12-02/qualification-v1/runtime.json). The helper source and build procedure are [documented here](../../cloud32b-matched-2026-12-06/OPERATIONS.md). Rebuilding with different compiler dependencies may not reproduce the executable hash; use the retained exact artifact for this exact replay. Container reconstruction for the original collection is in [prepare_remote.sh](../controller/prepare_remote.sh); the final raw archive retains actual OCI manifests, package inventory, runtime records and preflight logs.

Original retained assets:

- Model: `/home/yehia/ece750-work/project/shortcut-study/assets/models/Qwen3-32B-Q4_K_M.gguf`.
- Server and OCI archive: `/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206/`.
- Helper: `/home/yehia/.codex/worktrees/cloud32b-matched-interface/ece750-work/project/shortcut-study/assets/runtime/cloud32b-vocabulary-20261206/cloud32b-vocabulary`.
- Self-contained frozen checkout: the same worktree's `project/shortcut-study/assets/runtime/cloud32b-pilot-source-e484ba3c/checkout`.

## Native replay command

Set the five paths below to your verified local copies. Mounting them at the original absolute paths preserves the runtime evidence without edits. The command below mirrors the executed [WSL replay helper](operations/cloud32b-replay.py), with configurable host paths and a fresh output directory.

```bash
pilot_source=/absolute/path/to/complete-frozen-checkout
pilot_model=/absolute/path/to/Qwen3-32B-Q4_K_M.gguf
pilot_server=/absolute/path/to/llama-server
pilot_vocabulary=/absolute/path/to/cloud32b-vocabulary
pilot_evidence=/tmp/cloud32b-pilot-published-evidence
pilot_replay=/tmp/cloud32b-pilot-published-replay
mkdir "$pilot_replay" || exit 1

for pilot_number in 1 2 3 4 5 6 7 8; do
  pilot_shard=$(printf '%03d' "$pilot_number")
  bwrap --ro-bind /usr /usr --symlink usr/bin /bin \
    --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --ro-bind /etc/ld.so.cache /etc/ld.so.cache --proc /proc --dev /dev \
    --ro-bind "$pilot_source" /study \
    --ro-bind "$pilot_model" /models/Qwen3-32B-Q4_K_M.gguf \
    --ro-bind "$pilot_server" /build/bin/llama-server \
    --ro-bind "$pilot_vocabulary" /build/bin/cloud32b-vocabulary \
    --ro-bind "$pilot_evidence" /cloud-study \
    --tmpfs /tmp --unshare-all --die-with-parent --chdir /study \
    --setenv PYTHONPATH /study/project/shortcut-study/src \
    /usr/bin/python3 -B -m shortcut_study.cloud32b_pilot.operator replay \
    /study/project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/package.json \
    "/cloud-study/pilot-state/pilot/shard-$pilot_shard" \
    > "$pilot_replay/shard-$pilot_shard.json" \
    2> "$pilot_replay/shard-$pilot_shard.stderr"
  pilot_status=$?
  printf '%s\n' "$pilot_status" > "$pilot_replay/shard-$pilot_shard.status"
  test "$pilot_status" -eq 0 || exit "$pilot_status"
done
```

Each report should contain 12 rows, no interruptions, no undelivered call IDs, and equal executed/delivered result counts. Compare the reports with `verification/replay-shard8/`; earlier replay directories document checks performed before later collection began. The independent review separately reconstructs the same evidence. Native replay success establishes evidence consistency; the registered recording-quality decision, task correctness and study interpretation remain distinct.

The [final summary and rows](analysis/final/) use the frozen robust-answer-v1 policy and the exact [retrospectively rescored Mac panel](../../robust-grading-v1-2026-12-06/evaluation/rows.jsonl). The summary's `independent_recording_acceptance` field is deliberately always false: the summarizer does not issue acceptance. Consult the separately issued final review for that decision.
