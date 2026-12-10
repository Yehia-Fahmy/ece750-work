# Proposed bounded development rental

Status: prepared; **new US$5 spend approval pending**. One first-attempt development conversation only. No matched qualification/pilot cases are included in this budget or execution. No provider API was called during this preparation.

## Configuration and cost

Reuse Lambda's single `gpu_1x_a6000` in `us-south-2`, the prior selected region, only if current account capacity and the reviewed runtime are available. The public one-GPU listing checked December 6, 2026 is US$1.09/hour for a 48 GB A6000, 14 vCPUs, 100 GiB RAM and 512 GiB local SSD. The controller requires exactly 109 cents/hour and does not substitute another GPU or region. [Lambda pricing](https://lambda.com/pricing)

Proposed budget: **US$5 total**, allowing for setup, the single smoke case, export, review and tax. Initiate exact-instance termination by 90 minutes from the launch attempt; target confirmed release by 120 minutes. At the posted rate, 90 minutes costs about US$1.64 and two hours US$2.18 before tax. These are estimates, not a bill. Lambda bills running instances in one-minute increments and adds tax based on billing location; compute continues to accrue while an instance is idle. [Lambda billing](https://docs.lambda.com/on-demand-cloud/billing/)

Create no persistent filesystem, snapshot or extra instance. Model and runtime use included local disk. Retain results on the Mac controller throughout. Do not extend the rental or start another allocation if the smoke is slow or fails; preserve the attempt and shut down. The controller requests shutdown but cannot guarantee a provider-side financial cap during network/controller failures. Keep a separate dashboard/manual shutdown path, and reconcile posted usage and subsequent invoice. Escalate any unexpected charge rather than silently treating it as approved.

## Controller preflight before purchase

Use the previous Mac controller and its `lambda-cloud-api-key` Keychain service. The WSL implementation host has no such credential or access to the retained private Mac binary/image delta. On the Mac, verify the reviewed helper, retained server executable, runtime delta and full checkout hashes before transfer; check that the registered `mac public` SSH key matches the available SSH agent. Verify an empty instance/filesystem inventory and current regional offer with authenticated read-only API calls. Reconfirm dashboard access and keep the Mac awake using its established procedure.

Restore the same immutable OCI image/configuration and package inventory specified by the [historical runtime](../cloud-qualification-2026-12-02/qualification-v1/runtime.json), using the previously recorded native-archive import recovery if needed. The target must match driver 580.105.08, the exact executable/template/model hashes and full 65/65 GPU layer offload. Reject a changed image/driver/binary; do not improvise a new runtime within this smoke. The new helper is a separate static executable mount.

The bounded [controller/rental.py](controller/rental.py) derives from the historical controller, uses a fresh dedicated evidence directory, refuses nonempty account inventory, launches once, waits until its stop file or 90-minute deadline, and terminates only its own instance. It records a two-hour release target and retries termination until absence is confirmed. Its three tests use a fake API and clock. Running the command below is a paid action and is permitted only after the researcher explicitly approves the new US$5 budget:

```sh
CLOUD32B_SMOKE_EVIDENCE=/absolute/owner-only/mac/smoke-controller \
  python3 controller/rental.py launch --approved-budget-usd 5
```

Keep this controller running independently of setup/inference. Record its exact instance ID and UTC termination time. Authenticate the VM host key through the provider-authenticated endpoint as in the previous run. Export raw evidence and the registry continuously over pinned SSH. A stop file in the controller evidence directory requests early termination. Terminate by cutoff even if collection/export is incomplete; inspect provider instance/filesystem inventory afterward.

## Exact smoke admission and execution

Use a complete checkout containing the pinned Mac base and this reviewed candidate, the copied static helper, [assets-container.json](assets-container.json), and [development-package-v2.json](development-package-v2.json). Use a new state directory `/cloud-study/development-state`. After approved spending and successful preflight, a separate exact admission file must contain:

```json
{
  "accepted": true,
  "reviewer": "actual non-author reviewer identity",
  "package_sha256": "050f9e5762bd7711fb98cd927adf69f8de7be884eba560e5b38a0863aff93a92",
  "assets_sha256": "cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6",
  "state_directory": "/cloud-study/development-state",
  "stage": "development",
  "live_collection_authorized": true,
  "max_attempts": 1,
  "prerequisite_decisions": {}
}
```

This example is not an admission; the committed CPU decision explicitly does not authorize collection. Publish the actual admission's file SHA-256 before launch. In the network-isolated scientific container, with the existing read-only model/server/checkout mounts and a read-only helper mount at `/build/bin/cloud32b-vocabulary`, run:

```sh
python3 -B -m shortcut_study.cloud32b_matched.smoke collect \
  --manifest /study/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json \
  --assets /cloud-study/assets-container.json --state /cloud-study/development-state \
  --approval /cloud-study/development-admission.json \
  --approval-sha256 "$PUBLISHED_ADMISSION_SHA256"
```

Set `PYTHONPATH=/study/project/shortcut-study/src`. Retain the previous Docker isolation/ownership flags from the [operations procedure](../cloud32b-matched-2026-12-06/OPERATIONS.md). The same constrained grammar, reasoning, 16k context, 8k generation budget and 24-turn limit apply. The external timer bounds billing regardless of those token/turn limits. No automatic retry or qualification continuation is allowed.

Export and independently hash the full sealed state, including any startup failure or interrupted prefix. Replay the single shard with `python3 -B -m shortcut_study.cloud32b_matched.smoke replay MANIFEST /cloud-study/development-state/development/shard-001` in a fresh offline environment with the exact assets available at their recorded paths. The reviewer must establish an actual target request and delivery, nonempty native reasoning before/after the result, a correct final, faithful reconstruction of all raw evidence, clean server/GPU release and an independently verified off-instance copy. Failure is retained and stops progression. A successful development check is engineering evidence, not qualification of the 39 matched checks or approval of the 96-case pilot.
