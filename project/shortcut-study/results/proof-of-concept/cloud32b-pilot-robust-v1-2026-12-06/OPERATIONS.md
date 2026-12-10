# Direct 96-case pilot operations

This replaces the planned 39-case execution for the user's explicit direct-pilot request. Preserve the older package unchanged. The new `cloud32b_pilot` operator accepts only `pilot`, uses eight shards of twelve, and requires no capability qualification decisions. Read [PROTOCOL.md](PROTOCOL.md) before admission.

## Cost and availability

One Lambda `gpu_1x_a6000`, region `us-south-2`, price exactly 109 cents/hour, no persistent filesystem and no automatic second allocation. Request **$10 before tax for this pilot**. Planning estimate **4–6 hours / $4.36–$6.54**. The final Mac panel used 175,419 generated and 612,684 prompt tokens across 382 generations. At the short 32B smoke's approximately 26.5 generated and 1128 prompt tokens/second, equal workloads would need about 1.99 hours of model time. Actual 32B behavior can differ; setup/downloads, eight server starts, replay, export and review require additional time.

No new shard after 5.5 hours; independent termination at 7 hours; release target 8 hours (nominal $8.72), leaving $1.28 below the $10 pre-tax authorization for delays. Release promptly when done. These are operational controls, not a provider hard billing cap. No promise that all96 complete within this bounded attempt; an incomplete attempt remains reported and never automatically retried.

Official [Lambda instance pricing](https://lambda.com/instances) and [billing](https://docs.lambda.com/public-cloud/billing/) checked December 6. The authenticated API preparation check returned 109 cents/hour, **no A6000 regions with available capacity**, zero instances and zero filesystems. This is a snapshot, not a capacity reservation. Recheck immediately before allocation; refuse changed price, missing approved region or nonempty inventory. Do not substitute another SKU or price without a concrete new spend decision.

## Local validation

From repository root:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study.cloud32b_pilot.operator verify project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/package.json
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p test_cloud32b_pilot.py -v
python3 -m unittest discover -s project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/controller -p 'test_*.py' -v
```

These are CPU-only and do not rent or infer. The archived Mac pilot can be rescored on CPU. New native replay requires the pinned actual model/vocabulary helper at the recorded paths; it does not generate answers.

## Before allocation

Complete independent preparation review and record the user's agreement to the new $10 pilot budget. The prior qualification proposal explicitly excluded this pilot; do not silently reuse its admission. Preserve the user's decision to skip qualification. Check latest WSL consumed registries and attempted cloud prefixes against the frozen freshness audit. The audit covers available tracked history, not unknown external uses.

Use a fresh owner-only controller directory:
`/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-pilot-robust-v1-20261206/run-01/controller`.
Use the already configured WSL key/API credential; no Mac transfer is needed. Keep all credentials out of logs, Git and evidence exports.

Verify WSL systemd user linger, clock, at least60GB available disk, Linux tools and Windows interoperability. Create a separate owner-only sibling `run-01/keeper` directory. Start and verify the new `controller/keepalive.ps1`, bounded to10hours, before allocation; it writes only to that keeper directory so the rental controller directory stays empty. Its path is specific to run-01; any change of directory must be reviewed before use. Keep the host online through confirmed release and then create `run-01/keeper/keepalive.stop`. This retains the temporary wakefulness approach; do not permanently change Windows power settings.

Only after budget agreement and capacity confirmation, invoke:
`python3 controller/start_detached.py NEW_CONTROLLER_DIRECTORY --approved-budget-usd 10`.
The separate systemd420-minute termination timer is armed and checked before launch. The services receipt records controller_start_unix. The controller environment is `CLOUD32B_PILOT_EVIDENCE`, with one unique reservation, no relaunch, owner-only state and additive WSL exports every20seconds. Its monitor lasts10hours; cleanup continues retrying only the owned instance. Never bypass the detached launcher. `touch CONTROLLER/stop` requests early release; `CLOUD32B_PILOT_EVIDENCE=CONTROLLER python3 controller/rental.py recover` is idempotent no-allocation cleanup.

## Bootstrap and target admission

Freeze a local commit and create a self-contained checkout/bundle containing it and the pinned Mac/source Git objects; the runtime verifier uses `git show`. A linked worktree with external `.git` paths is not sufficient inside the isolated `/study` mount. Preserve model/runtime source files and copy them only to the new target. Use the existing WSL pinned `llama-server`, thin OCI archive and CPU vocabulary helper; do not move originals.

`controller/bootstrap.py` obtains an authenticated SSH host key using the provider's TLS-authenticated Jupyter endpoint. `controller/gpu-ssh` requires that host key and the existing WSL SSH identity. Never use an unverified `ssh-keyscan` result as authority.

On the new target, place the frozen checkout/runtime inputs under `~/cloud32b`, export the exact `FROZEN_SOURCE_REVISION`, and run `controller/prepare_remote.sh`. It checks driver/server/helper/model/container/package bytes, reconstructs the pinned image using public-image `--src-no-creds`, and creates fresh `pilot-state`. Model download may resume during setup; this is not an actor retry. Setup failure is retained and triggers release unless a separately reviewed non-actor recovery is feasible within budget.

Run `controller/target_preflight.py` inside the pinned offline read-only container with the same asset/evidence mounts as collection. It validates the new package, runtime files, exact dependency inventory, fresh state, idle GPU and four native vocabulary IDs, without model generation. Verify container isolation, actual GPU identity/driver, WSL export destination, active external timer and Windows keeper. Record the receipts in the new run; do not manufacture them before allocation.

A non-author live admission binds the actual package/assets/state/reviewer, `stage=pilot`, `accepted=true`, `live_collection_authorized=true`, `direct_exploratory_pilot=true`, `qualification_required=false`, and `prerequisite_decisions={}`. It also binds `policy_sha256`, `budget_sha256`, `spend_approved_usd=10`, `target_preflight_sha256`, `controller_services_sha256`, `freshness_review_sha256`, `keeper_receipt_sha256`, `controller_start_unix` and the exact `no_new_shard_after_unix=controller_start_unix+19800`. The reviewer inspects the underlying receipts and publishes the admission's SHA-256; nonempty digest fields alone do not prove the checks. Save it at target `evidence/pilot-admission.json` for state `/cloud-study/pilot-state`.

## Collection, export, replay and closeout

For shards1–8 set `PILOT_STAGE=pilot`, `PILOT_SHARD=N`, and `PUBLISHED_ADMISSION_SHA256`, then invoke the new `controller/collect_remote.sh` on the target. It launches exactly one twelve-case shard in the pinned offline, read-only, cap-dropped container and refuses existing logs. It calls:

```sh
python3 -B -m shortcut_study.cloud32b_pilot.operator collect --manifest PACKAGE --assets ASSETS --state /cloud-study/pilot-state --stage pilot --shard N --approval ADMISSION --approval-sha256 PUBLISHED_SHA256
```

After each shard, verify process exit/port release/GPU idle, seal, all reserved IDs and off-instance export hashes. Replay with `python3 -B -m shortcut_study.cloud32b_pilot.operator replay PACKAGE SHARD` in the pinned CPU environment before opening the next shard. Preserve original absolute target asset paths through read-only mounts and provide the self-contained frozen checkout at `/study`; never edit archived runtime records to make paths fit. Replay returns legacy outcomes plus robust answer scores; it does not automatically accept the pilot. An independent final reviewer assesses the frozen recording criterion.

Stop immediately on an unresolved runtime/capture/delivery failure, keep the attempted prefix and all remaining unopened IDs, and export before termination when possible. The timer takes precedence over attempts to finish or diagnose. Never change model settings or task selection midway to improve completion. Completed collection does not justify keeping a billed idle GPU for CPU analysis. After verifying WSL retention, request release and independently confirm instance termination/absence and zero attached filesystems. Stop remaining local units/keeper only after release is confirmed. Record measured duration/cost separately from this estimate.

No push, final-study claim, qualification collection, additional pilot, re-rental or alternate GPU is included in this package.
