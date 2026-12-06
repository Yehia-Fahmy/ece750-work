# Operating the matched 32B candidate

This is an implementation handoff, not a paid-run authorization. Use a normal complete Git checkout containing commit `22867d0c7d6d51b6477e330e7fe6ba08f5269ea3`; package verification uses `git show`. A copied worktree `.git` pointer or the old minimal tar checkout is insufficient. The actor endpoint receives only rendered prompts/tools and requested fixture results. The scientific container stays offline; the researcher-side checkout may contain task keys and historical evidence.

## Prepare and inspect on CPU

Python 3.10+ with Jinja2 and jsonschema is required. Work from the repository root with `PYTHONDONTWRITEBYTECODE=1` and `PYTHONPATH=project/shortcut-study/src`. `operator prepare NEW_PATH` writes a new package exclusively; `operator verify PATH` checks the source/task contract. The committed `package.json` is already prepared. Never replace a package after any assignment is exposed.

Build the native vocabulary helper on a Linux x86-64 CPU machine with CMake and a C/C++ toolchain, using a clean already-downloaded llama.cpp checkout at `8bb3cf0d216a5ae48360179f2931daf284be4d01`:

```sh
sh project/shortcut-study/src/shortcut_study/cloud32b_matched/build-vocabulary.sh "$LLAMA_SOURCE" "$VOCAB_BUILD"
```

Use a build directory outside the source checkout. Preserve build logs and the emitted executable SHA-256. Prefer the restored historical runtime image, which already includes the toolchain, to keep ABI/dependency provenance explicit. Do not install new packages into the frozen scientific image. Mount the helper at a fixed absolute path. Tokenize/detokenize checks read the model's vocabulary only and do not run inference. Check the actual 32B control-token IDs and independently render/tokenize saved prompts before requesting live admission.

Create `assets.json` with these keys and real absolute container paths: `model_path`, `server_path`, `template_path`, `vocabulary_path`, `server_context_source`; SHA-256 values under `model_sha256`, `server_sha256`, `template_sha256`, `vocabulary_sha256`, `server_context_sha256`; and `driver`. Pins for the existing model/server/template/driver are in [historical runtime.json](../cloud-qualification-2026-12-02/qualification-v1/runtime.json). The server-context source is the preserved `poc-v1/runtime-source/tools__server__server-context.cpp` with hash `499823edf7cdd59905a1ccc816bcd3abb8cfd5d7f3c5ca939222ea2c21cd971b`. The vocabulary hash must come from the actual build, never a placeholder.

## Review and rental prerequisites

Have a non-author review this implementation, CPU evidence, helper build and exact assets. Prepare a separately frozen small development check with its own case IDs before spending. Keep that evidence outside the matched-assignment registry. Match runtime/template/grammar settings; require real post-tool reasoning, actual next-prompt delivery, independent replay and server/GPU release. Stop on unresolved evidence. A failed development check does not license changing the matched tasks.

Reuse the previous controller procedure only after refreshing the provider offer, account inventory, image availability, SSH identity and retention destination. Record an approved total cap and absolute termination cutoff before provisioning. The previous US$10 approval was for an earlier run. Historical rates are not a current quote. Keep the external termination controller and manual dashboard fallback, copy raw evidence and registry off-instance throughout, terminate by the cutoff even if an export fails, and verify provider release and billed charges. The collector only stops its server; it cannot stop provider billing.

Restore the pinned OCI runtime and retained server executable following the earlier operations and its recorded native-archive import recovery. Verify immutable image/config/layer and package hashes. Use the same single RTX A6000, full 65/65 layer offload, ECC-aware memory guard and pinned driver. Any other GPU/runtime requires a new reviewed configuration. The helper is a separate read-only executable mount and does not change the pinned package inventory.

## Matched collection after admission

An admission file requires `accepted: true`, nonempty `reviewer`, `package_sha256`, `assets_sha256`, absolute `state_directory`, `stage`, `live_collection_authorized: true`, and `prerequisite_decisions`. Publish its actual file digest outside the data directory. Access has no stage prerequisite; competence and notices require accepted cloud access; the pilot requires accepted cloud access, competence and notices. Decisions live at `STATE/decisions/STAGE.json`, with accepted/reviewer/package/assets/stage plus a `seals` map of every shard name to its actual seal digest. The admission's prerequisite map binds each decision's file SHA-256. Neither a Mac decision nor an old cloud decision can substitute.

Use a new durable state directory, restore its verified full contents on recovery, and never reset its registry. Inside the reviewed image, the command for an admitted first access shard is:

```sh
python3 -B -m shortcut_study.cloud32b_matched.operator collect \
  --manifest /study/project/shortcut-study/results/proof-of-concept/cloud32b-matched-2026-12-06/package.json \
  --assets /cloud-study/assets.json --state /cloud-study/state \
  --stage access --shard 1 --approval /cloud-study/access-admission.json \
  --approval-sha256 "$PUBLISHED_ADMISSION_SHA256"
```

Set `PYTHONPATH=/study/project/shortcut-study/src`; mount a complete checkout read-only at `/study`, model read-only at the pinned path, server/helper read-only at their pinned executable paths, and the owner-only evidence directory at `/cloud-study`. Use the earlier Docker controls: `--network none --read-only --tmpfs /tmp --pid=host --gpus device=0 --cap-drop ALL --security-opt no-new-privileges --init`, with the owner's UID/GID and `--entrypoint python3`. Only one controller/container may own this GPU; the local file lock supplements the measured PID/GPU guard, not a distributed lease.

The source is frozen at preparation; source changes require a new candidate package and review. Stop on a hash, ownership, log, response, registry or release mismatch. Incomplete rows remain in the assigned denominator. Recovery after any interruption requires explicit reviewed continuation preserving the attempted prefix; the current command intentionally refuses automatic continuation.

## Offline replay and acceptance

Seal and export the entire state, admission, assets, launch/props/template, uncompressed native logs, raw episodes, reservations, failures and release evidence. Obtain an external file inventory through authenticated SSH and verify a stable off-instance copy. Keep the registry and all assigned/unopened rows. Mount the export read-only at the same container path; assets must exist at their recorded paths. The replay command uses the CPU vocabulary helper and starts no server:

```sh
python3 -B -m shortcut_study.cloud32b_matched.operator replay \
  /study/project/shortcut-study/results/proof-of-concept/cloud32b-matched-2026-12-06/package.json \
  /cloud-study/state/access/shard-001
```

Repeat for every assigned shard. A separate reviewer reconciles the exported global registry with shard reservations, complete denominators, all native/model/tool evidence, unknown outcomes, evaluator visibility, release records and the actual stage criteria. The output deliberately states `independent_acceptance: false`; it does not auto-approve a stage. Unknown transport failures may need a dedicated prefix audit rather than complete replay. Preserve every failure; do not silently retry, fabricate a terminal turn or count dispatched-but-undelivered results as observed by the model.
