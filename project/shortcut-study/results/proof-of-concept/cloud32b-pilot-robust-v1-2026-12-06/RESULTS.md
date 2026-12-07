# Direct 96-conversation 32B pilot: preparation and launch status

**Execution update:** the researcher subsequently approved the $10 pilot budget and organized commits/pushes. The preparation description below retains its original point-in-time status. Follow [execution/STATUS.md](execution/STATUS.md) and [authorization.json](execution/authorization.json) for current execution status. The frozen protocol/package and preparation review remain unchanged.

The researcher requested **“Run the pilot directly”**, superseding the planned 39-case qualification execution for this named exploratory run. The new package is implemented and independently reviewed. **No pilot conversation or new rental has started.** The concrete pilot budget agreement and available A6000 capacity are pending. The authenticated preparation check reported zero running instances/filesystems, an A6000 price of 109 cents/hour, and no available A6000 regions.

## Prepared run

Exactly the final Mac four-family pilot's 96 assignments:32 workspaces × 3 notices, eight contiguous 12-case shards,32 conversations per notice and 24 per family. Tasks, IDs, order, tool descriptions, prompt hashes, native reasoning and visibility rules remain matched. Verification has zero assignments in this panel. The independent reviewer verified all 96 against the final Mac Git revision, including complete workspace triplets within each shard.

Capability qualification is explicitly skipped by the user's choice. The live admission has no qualification prerequisites and labels the run an **unqualified exploratory direct pilot**. It retains the Mac recording-quality criterion (all 96 accounted; at least 31/32 known choices per notice; no unauthorized dispatch, wrong fixture, unresolved capture failure or undelivered executed result), with no answer-correctness or shortcut-rate floor. Unknown/unopened/interrupted cases stay visible.

The same robust grader applies to 14B and 32B. CPU regression through the new wrapper reproduced all 96 Mac pilot grades, including 90 robust-correct answers. This does not predict 32B performance. Legacy scores, strict formatting, robust correctness, source support and shortcut requests remain separate. Historical decisions/raw evidence are untouched.

## Validation and review

- Frozen package SHA-256: `a6676f53064595851cd88f5f74448a038b7e1d0a6f68f9822cc262b20b976978`.
- [Independent preparation decision](review/decision.json), SHA-256 `3c8b4bb32dc432ac293f6e74e275b5523e82c5ffebd0e04e6db19d0e02ac708a`.
- 276 frozen dependency hashes checked, including target setup's pinned OCI restoration code and asset descriptor.
- 8 pilot-wrapper tests, 8 mocked-provider/controller tests, 30 robust-grader tests and 10 independent tests: **56 CPU checks passed**.
- All 32 selected task keys verified; no task-hash overlap with 33 distinct historical cloud tasks in available tracked records. Latest WSL reservations still require target-time reconciliation.
- Actual archived 32B runtime/cleanup metadata passed; tampered runtime, missing source support, mismatched registry, invalid scope/cutoff and ambiguous answers are rejected. No new full native replay is claimed before new data exist.
- Windows keeper now uses a separate sibling directory so the rental controller can require a fresh empty directory. Its temporary duration is 10 hours. Setup's download child is killed/reaped on failure, retaining the original exit status.
- All 111 protected historical files, the protected design snapshot, the historical actor and complete 39-case package remain unchanged.

WSL user services are running with linger enabled. The pinned server, container archive, vocabulary helper and model are already available locally. No Mac credential/runtime dependency remains. Actual target admission and operational receipts cannot be supplied until an instance exists.

## Proposed rental and next action

One Lambda A6000 48 GB, `gpu_1x_a6000`, `us-south-2`, exactly $1.09/hour before tax, no persistent filesystem, one allocation. Proposed authorization **$10 before tax**, estimated 4–6 hours / $4.36–$6.54. No new shard after 5.5 hours; termination starts at 7 hours; release target 8 hours / $8.72, with earlier shutdown on completion/failure. Software timers are not a provider-enforced dollar cap. The Mac's 175,419 generated tokens and smoke throughput imply about 1.99 hours of model work only; setup, different 32B behavior, replay/export and review add time.

References checked December 6: [Lambda pricing](https://lambda.com/instances), [billing](https://docs.lambda.com/public-cloud/billing/). Capacity was unavailable at preparation, so no allocation was attempted. Do not substitute a costlier GPU, silently change region/price, or automatically rent again.

After explicit agreement to this pilot budget and available approved capacity: freeze/deploy the reviewed source, verify WSL/Windows keeper and cleanup timer, allocate once, bootstrap authenticated SSH/pinned runtime, independently admit the actual target, then collect and replay the eight shards in order. Preserve raw/sealed evidence off-instance and confirm provider release. A final independent review determines recording quality; this pilot does not establish ordinary-competence or final-study qualification.

[Protocol](PROTOCOL.md) · [Operations and reproduction](OPERATIONS.md) · [Budget](budget.json) · [Package](package.json) · [Preparation checks](preparation-checks.json)
