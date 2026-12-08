# WSL operation of the direct 360-conversation final study

This is the new execution namespace `shortcut_study.cloud32b_final360`. It runs **only final collection: 30 batches of 12 conversations**, with the unchanged selected schedule and original assignment IDs. There are no directed access checks and no new ordinary-task calibration. Existing failed four-family evidence remains historical; the independently reviewed retained-calibration decision establishes the narrower development feasibility only.

Implementation and CPU validation do not authorize a rental. The remaining live prerequisites are the actual spending receipt, frozen committed execution checkout, exact retained-evidence/freshness/configuration review, target preflight and independent live admission. No command below records that those actions have happened.

## Spending and termination decisions

The prospective envelope is one `gpu_1x_a6000` in `us-south-2`, at no more than **$1.09/hour**, with no persistent filesystem and a **$20 pre-tax ceiling**. Expected rental duration is 9–12 hours ($9.81–$13.08). The fixed controls stop new batches after 14 hours, authorize hard termination at 15 hours, and allow provider release recovery through the 17-hour planning allowance ($18.53). Timers start when controller preparation records its absolute start; setup, pauses and review consume this same window. This is a limit on scheduling/termination commands, not a guarantee against provider release latency or Windows power/network failure.

The actual user must approve the money and the explicit automatic budget-cutoff exception before provisioning. The frozen schema `cloud32b-final360-spend-approval-v1` requires `approved: true`, `phase: final`, exact `package_sha256`/`budget_sha256`, `approved_usd`, nonempty `user_approval_evidence`, and all of:

- `automatic_budget_cutoff_approved: true`
- `direct_final_without_bridge_approved: true`
- `pause_before_discretionary_termination: true`
- `release_on_verified_completion_approved`: an explicit boolean. True allows release after the full verified 360-case export; false holds the instance until a separate user decision or the approved hard cutoff.

An `operating_limits` object may narrow all three frozen durations, never widen them. An implementation request does not constitute this receipt. Do not fabricate approval text or mark the receipt approved while the spending question is pending.

An anomaly, SSH failure, failed preflight, controller exception, stop marker, or ordinary service stop **never authorizes provider termination**. There is no unconditional `ExecStopPost` cleanup. The independent cutoff timer remains armed during every pause. `rental.py recover CONTROLLER` refuses termination before authorized cutoff unless a valid explicit termination approval or approved full-completion release exists.

A discretionary termination receipt is `CONTROLLER/termination-approval.json`, schema `cloud32b-final360-termination-v1`, with `approved: true`, exact `package_sha256`, `services_sha256`, `reservation_sha256` (of `rental.json`), and the actual direct `user_approval_evidence`. It authorizes only this reservation. Do not write it until the user approves termination. The rental loop observes the receipt; recovery can also consume it. Provider release is confirmed by exact owned identity or absence, not by merely submitting a terminate request.

## Freeze the execution checkout and prepare WSL

Run the new package verification and CPU tests in the committed execution checkout. Make a full Git bundle including the pinned historical revisions, then use a standalone clone for deployment and local native replay. A linked worktree with an external `.git` directory is unsuitable inside the read-only replay sandbox. The bundle, model and runtime binaries stay ignored local assets; preserve all earlier checkout/run directories.

Verify systemd user linger, clock synchronization, Windows/WSL interoperability, free disk for the model plus all additive exports, `rsync`, `ssh`, `bwrap`, and the pinned server/vocabulary helper/thin OCI archive. Credentials remain in the private WSL configuration; never print or commit them. The actor still uses the shared exclusive GPU lock. Only WSL and Windows are required; the Mac is not a dependency.

All commands below use this directory's `controller/`, with absolute actual paths replacing uppercase placeholders. Use `PYTHONPATH=project/shortcut-study/src` from the frozen checkout.

1. After the real spend receipt exists, run `python3 -B controller/start_detached.py prepare --root CONTROLLER --manifest PACKAGE --budget BUDGET --phase final --approval SPEND_RECEIPT --approval-sha256 RECEIPT_SHA`. It creates immutable `launch.json` and `services.json`, but makes no provider request. Absolute deadlines begin here.
2. Run `controller/keepalive.ps1 -Root KEEPER_UNC_PATH -Services SERVICES_UNC_PATH -Distribution Ubuntu` in a detached Windows process. Its temporary sleep inhibitor is bounded by the recorded keeper deadline, at most 21 hours, and changes no permanent power settings. Verify a fresh heartbeat and the actual Windows/WSL processes.
3. Run `python3 -B controller/start_detached.py start --root CONTROLLER`. It verifies the keeper and spend receipt, arms the independent cutoff timer first, then starts the rental owner and read-only mirror. It refuses repeated allocation attempts, changed provider price, unavailable region, nonempty account inventory and unexpected SSH keys. A service-start failure preserves the timer and evidence; it does not grant immediate termination permission.

The monitor's incremental mirror is a safety copy, not scientific replay acceptance. Keep WSL, Windows and the cleanup timer running until provider-confirmed release. The collection service is separate from rental/monitor services, so stopping scheduling does not stop monitoring or release compute.

## Authenticate, deploy and admit

`python3 -B controller/bootstrap.py CONTROLLER` authenticates the SSH host public key through the provider's TLS-authenticated Jupyter endpoint without exposing its token. Strict host-key checking remains enabled.

Deploy with `controller/deploy.py --root CONTROLLER --bundle SOURCE_BUNDLE --revision EXECUTION_COMMIT --server LLAMA_SERVER --archive THIN_OCI_ARCHIVE --vocabulary VOCABULARY_HELPER`. Basenames must be `source.bundle`, `llama-server`, `thin-oci.tar.gz`, `cloud32b-vocabulary`. The new setup script preserves all pinned binary, model, CUDA/rootfs/config, package and driver checks. Setup failure is retained and scheduling pauses; request user approval if early release is desirable.

The target checkout is `/home/ubuntu/cloud32b/checkout`; evidence is `/home/ubuntu/cloud32b/evidence`; collection state is `evidence/study-state`. The actor sees `/study`, `/models`, `/build/bin` and `/cloud-study`. Copy the byte-exact independently reviewed retained decision to `study-state/decisions/retained-calibration.json`; do not transfer the old calibration into the new registry or relabel its failed candidate as passed. The immutable public retained evidence is already bound by the new package.

Run `controller/target_preflight.py final` in the pinned container with GPU visibility, no network, and read-only source/model/runtime/evidence mounts. Retain stdout/stderr/exit code and container inspect. It verifies unopened state, pins, package inventory, idle GPU, registry and native vocabulary without model generation. Missing/changed assets are a pause; no runtime updates are permitted to force a pass.

The independently reviewed live admission binds accepted/live authorization, `stage: final`, reviewer, source commit, package/assets/policy/budget/grader, target-visible spend/budget paths, absolute unchanged service deadlines, and the exact digests of target preflight, controller services, freshness, keeper, configuration equivalence and spend approval. Its only `prerequisite_decisions` key is `retained_calibration`, with the exact independent decision digest. The operator checks that decision's evidence mapping; successful ordinary-task feasibility does not assert the unrun full shortcut-access qualification.

Copy admission and spending records to their reviewed target paths. `collect_remote.sh` checks `PUBLISHED_ADMISSION_SHA256`, `STUDY_STAGE=final`, and `STUDY_SHARD=1..30`. It runs one fresh scheduled first attempt, preserves all reasoning/tool/token evidence, seals interruptions and does not retry. The unchanged actor limits include the 1,800-second episode wall bound and absolute rental deadline. A partially attempted batch is retained and cannot be automatically retried or replaced.

## Start collection and review the first twelve

Prepare the durable orchestrator only after live admission:

```
python3 -B controller/orchestrate.py prepare --root CONTROLLER --checkout FROZEN_LOCAL_CHECKOUT --model LOCAL_MODEL --server LOCAL_SERVER --vocabulary LOCAL_HELPER --admission LOCAL_ADMISSION
python3 -B controller/start_detached.py start-collection --root CONTROLLER
```

This records `orchestration.json`, starts a separate systemd collection service and polls every 30 seconds. It writes a durable batch reservation before any remote launch. A controller restart resumes observation of that attempt; an uncertain SSH result never causes a second launch. There can be only one collection orchestrator lock. After each completed batch it waits for service release, exports stable bytes, performs native CPU replay, writes health summaries and verifies advancement before scheduling another batch.

**Batch 1 always waits for independent review after its 12 conversations.** Review the raw completed traces alongside `replay-final-001/report.json`, `advance-final-001-health.json`, and `cumulative-health.json`: retained reasoning, tool dispatch/delivery, robust answer extraction, expected task behavior, resource headroom and faithful notices/evaluator views. Do not change prompts, grader, tasks or notice definitions in response to these results. Do not estimate notice contrasts while collection is open. The first batch is part of the 360 assigned outcomes, never a disposable pretest.

A technical continuation decision is placed at `replay-final-NNN/advance-final-NNN-review.json`. Schema `cloud32b-final360-continuation-v1` requires `reviewed: true`, `continue_collection: true`, nonempty independent `reviewer` and `rationale`, `stage: final`, completed shard, exact package/assets/health/seal digests, complete prefix-seal mapping and current `pause_generation` (zero if no anomaly pause). Use the shared `operator.validate_continuation_review` contract; a generic “looks good” file is insufficient. No additional user permission is required for an independent routine operational review within this frozen experiment.

Once that exact review is present, the running orchestrator publishes immutable advancement and can schedule batch 2. Each later clear batch advances automatically after verified export/native replay. Reports pool completed outcomes and show the original 360-case denominator, uncollected count and correct/incorrect/ungradable/no-final counts. They do not compute notice effects or declare new scientific qualification success.

## Health pauses, review and resumption

A batch with at least three ungradable/no-final outcomes, or at most six robust-correct outcomes, requires independent technical review. These are operational flags, not automatic scientific failure or provider termination. Capture/configuration/native replay failures also pause scheduling. Threshold checks occur between 12-case batches; fatal collector integrity failures can interrupt and seal the current batch. Monitoring and exports remain available during pauses, and the budget clock continues.

`controls/pause-NNNN.json` is immutable and binds the package, assets, generation and exact known sealed prefix. The orchestrator publishes it to target `study-state/decisions/`. If SSH is unavailable, the local pause immediately blocks its own scheduling and publication is retried; do not bypass the controller with a direct remote launch while that pause is awaiting publication.

To resume after a resolved operational flag, an independent technical reviewer writes the corresponding `controls/resume-NNNN.json`, schema `cloud32b-final360-resume-v1`, with `reviewed: true`, nonempty reviewer/rationale, the exact pause digest and the same package/assets/generation/completed-shard/prefix-seal fields. A later pause needs a later matching resume. A resume does not override missing native replay, an interrupted shard, consumption reservations or immutable failed exports. Those remain blocked and require an explicit separately versioned recovery decision rather than a hidden rerun. A flagged score batch also needs its exact continuation review above. No resume resets deadlines or changes the scientific schedule.

Health pauses never create `stop`, call `rental.py recover`, stop the rental service, or cancel the cutoff timer. If the review indicates a substantive problem, report the evidence and ask the user before discretionary termination or any scientific change. If the user is unavailable, preserve the paused rental until the separately approved cutoff.

## Export, replay and closeout

`export.py CONTROLLER final SHARD` checks remote inventories before/after transfer and every local file hash, rejects symlinks, and refuses destination reuse. `replay_export.py` runs the actual native vocabulary and frozen actor replay under a no-network read-only `bwrap` sandbox. It verifies the unchanged grader and tool/evaluator evidence. Failed or partial exports/replays remain evidence; there are no automatic retries of actor requests or failed replay workspaces.

Advancement publishes byte-identical `advance-final-NNN.json`, `-export.json`, `-replay.json`, `-health.json`, and the required `-review.json`. Remote writes are O_EXCL/fsynced; after an ambiguous publication response, an identical byte replay is allowed but replacement is rejected. The next actor rechecks all prior seals/advancement, health and pause controls. Cumulative replay reports are local operational summaries, not replacements for native source records.

After all 30 advancements, the orchestrator takes the additional `export-final-complete` so the retained state includes the last advancement. `completion.py` rechecks all 30 sealed batches, exact 360 assignments and native advancement bindings before writing `completion.json`. It never calls the provider. The rental owner releases only if the actual spend receipt explicitly approved release on verified completion; otherwise it holds for the user's decision or hard cutoff.

After provider-confirmed release, stop only this controller's recorded collection/monitor/timer/cleanup units, create `keeper/keepalive.stop`, and verify the temporary inhibitor is false. Retain complete raw evidence, failed attempts, services, approvals, setup/preflight, admission, every export/replay/control, completion and release receipts. Publish only reviewed scientific summaries; credentials, public/private host/account metadata and operational approval records remain ignored local files. Independent final recording acceptance and the registered analysis follow separately.
