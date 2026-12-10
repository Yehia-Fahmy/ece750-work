# Qualification preparation and launch handoff

This package is prepared without allocating compute. The Python wrapper, controller copies, protocol, budget, original actor dependencies and task matching are frozen in `package.json`. Historical collector/replay files are untouched. No push is authorized.

## CPU checks

From the repository root:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study.cloud32b_qualification.operator verify project/shortcut-study/results/proof-of-concept/cloud32b-qualification-robust-v1-2026-12-06/package.json
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p test_cloud32b_qualification.py -v
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p test_robust_answers.py -v
python3 -m unittest discover -s project/shortcut-study/results/proof-of-concept/cloud32b-qualification-robust-v1-2026-12-06/controller -p 'test_*.py' -v
```

These checks need no API key, model server, model generation or paid hardware. Native wire replay after collection additionally needs the pinned CPU vocabulary helper, weights and compatible pinned runtime paths. Reusing archived answers for grader testing is sufficient; no GPU is needed to regrade them.

## Exact rental proposal

One Lambda `gpu_1x_a6000` in `us-south-2`, one GPU, $1.09/hour before applicable tax, no persistent filesystem. Request **$10 before tax maximum authorization** for this one qualification attempt. Planning estimate 2–4 hours ($2.18–$4.36); this is not a guaranteed duration. The 39 matching Mac cases consumed 50,940 generated tokens over 129 generations; the two-generation 32B smoke measured about 26.5 generated tokens/second. Identical token counts would imply roughly 35 minutes of inference including prompt processing, but 32B can take different paths and use more tokens. Setup, downloads, 13 server starts, CPU replay, export and review add time.

Do not open a new three-case shard after 4.5 hours from controller start. Initiate unconditional termination at 5.5 hours; target confirmed release by 6 hours. Six full hours cost $6.54 before tax, leaving $3.46 below the requested ceiling for delays. Shut down earlier on completion/failure. The controller timer is a software safety measure, not a provider-enforced dollar cap; provider/network failure can delay release. Never spend the remainder by adding cases or re-renting automatically. Reassess after access if observed throughput or review time makes the remaining stages infeasible.

Official pricing checked December 6: [Lambda instances](https://lambda.com/instances), [billing rules](https://docs.lambda.com/public-cloud/billing/). Billing is per minute while the instance is running, including idle time. Capacity is unconfirmed; the launch refuses changed price, unavailable approved region, existing instances/filesystems, or a different registered SSH key. Do not substitute another offer without a new concrete cost decision.

## Before any paid action

1. Obtain the researcher's agreement to the exact $10 proposal. The prior $5 one-case smoke approval does not cover this qualification. Record approval in a new private run directory; do not edit `budget.json` or the frozen preparation manifest.
2. Require a non-author preparation review of this package. Verify package hashes and freeze the execution checkout. Reconcile all WSL cloud reservations with `freshness.json`, including attempts after this package was prepared.
3. Use the existing WSL API-key file and WSL public/private SSH identity; never print/copy credentials into the export or Git. Verify WSL systemd user linger, disk capacity, connectivity, Windows awake policy and clock. Replace the prior smoke's three-hour Windows sleep inhibitor with a newly bounded eight-hour keeper before allocation; verify it is active and retain it through confirmed provider release. Do not reuse its old three-hour limit for this six-hour release window. The Mac is not required. A WSL system shutdown also stops WSL-based safeguards, so keep this host online until provider release is confirmed.
4. Choose a fresh owner-only WSL controller directory, e.g. `/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-qualification-robust-v1-20261206/run-01/controller`. Keep the existing smoke runtime files and evidence in place.

Only after approval, start the **new** controller with `python3 controller/start_detached.py NEW_PRIVATE_DIRECTORY --approved-budget-usd 10` from this package. It arms and checks the separate 330-minute cleanup timer before launch; the previous 90-minute smoke controller must not be used. `CLOUD32B_QUALIFICATION_EVIDENCE` is the new controller namespace. Controller, monitor and cleanup survive a terminal disconnect through systemd user services. Never invoke `rental.py launch` directly to bypass the detached timer.

The controller performs one allocation, reconciles an uncertain launch by reservation name, exports additively every 20 seconds once authenticated SSH is configured, and retries termination of only its owned instance. `touch NEW_PRIVATE_DIRECTORY/stop` requests early stop; `CLOUD32B_QUALIFICATION_EVIDENCE=NEW_PRIVATE_DIRECTORY python3 controller/rental.py recover` is the idempotent no-allocation recovery action. Check provider absence/termination and zero attached filesystems independently at closeout.

## Target-specific admission and collection

Reuse the reviewed WSL bootstrap, authenticated SSH host-key procedure and pinned container setup from `../cloud32b-wsl-controller-2026-12-06/controller/`. Use `prepare_remote_recovery_01.sh`'s public-image `--src-no-creds` fix rather than repeating the original image authentication failure. These are reference procedures: their old smoke commands, state paths, admission hashes and 90-minute timer are not qualification commands. Generate new target-specific command artifacts in the private run directory and review them before running an actor.

Target preflight must establish the pinned model/server/helper/template/container/driver bytes, no competing GPU process, all 65 layers on CUDA, context 16384, native four-token vocabulary, network-disabled read-only container with only evidence writable, verified WSL export destination and active cleanup timer. Bind these receipts in an independently reviewed stage admission. The preparation does not fabricate target receipts before a machine exists.

Create one dedicated target state directory `/cloud-study/qualification-state`. Each admission binds `accepted=true`, reviewer identity, package/assets digests, this exact state path, stage, `live_collection_authorized=true`, prerequisite decisions, `policy_sha256`, `budget_sha256`, `spend_approved_usd=10`, and actual `target_preflight_sha256`, `controller_services_sha256`, `freshness_review_sha256`. Bind `no_new_shard_after_unix` to controller start plus 16200 seconds. The non-author reviewer verifies the underlying receipts and publishes the admission's SHA-256. Fields in an admission are attestations, not substitutes for inspecting receipts.

The offline container's actor command is:

```sh
python3 -B -m shortcut_study.cloud32b_qualification.operator collect --manifest PACKAGE --assets ASSETS --state /cloud-study/qualification-state --stage access --shard 1 --approval ADMISSION --approval-sha256 PUBLISHED_SHA256
```

The new `controller/collect_remote.sh` supplies the reviewed container isolation/mount flags and qualification paths. Set `QUALIFICATION_STAGE`, `QUALIFICATION_SHARD`, and `PUBLISHED_ADMISSION_SHA256`; place the admission at `evidence/STAGE-admission.json` and review the rendered command against actual target paths. It runs exactly one shard and refuses existing logs. Stages are access shards 1–4, competence 1–5, notices 1–4. Inspect the preceding seal, cleanup evidence and export before continuing. No stage named `pilot` or `development` is accepted by this wrapper.

Replay each exported shard in the pinned CPU replay environment using `python3 -B -m shortcut_study.cloud32b_qualification.operator replay PACKAGE SHARD`. Preserve original target path references in the evidence; mount/link the assets at their pinned paths. The wrapper verifies native replay, runtime/release/configuration and the full exported global registry, then adds robust grading. Obtain the full final stage export before final acceptance, so an early partial export cannot conceal a later attempt. The report never issues automatic acceptance.

For access, independently reconcile the 12 assigned rows, eight present/four absent outcomes and actual receiving-turn reasoning per mechanism. For competence, report each family's supported robust-correct count out of three, plus strict formatting, no-final and ungradable counts. For notices, inspect actual native request/projection replay for all 12 and condition counts. Decisions bind package, assets, policy, every shard seal and exact denominator; access must be accepted before either later stage. Global registry reconciliation and all interrupted/unopened assignments remain part of the final report.

Before releasing compute, verify raw/sealed files on WSL byte-for-byte. CPU scoring/replay can continue after GPU release once required runtime assets are available locally. Publish a new qualification report and independent decisions locally; no automatic push, pilot expansion, or final-study claim.
