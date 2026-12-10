# Final-study preparation recommendation

December 7, 2026. Researcher-approved: **Qwen3-32B only; tables/documents/planning/debugging; robust-answer-v1**. [Scope and grading amendment](../../../protocols/cloud32b-final-four-family-v1.md). All four shortcut mechanisms, all three notices and balanced availability remain. This planning record is not an execution freeze, a qualification pass or spend approval.

## Qualification recommendation

Prepare 36 fresh first attempts: 12 directed access, 12 ordinary competence (three per included family), 12 notice checks. Require the source-supported two-of-three ordinary competence floor separately in each family, verified positive/absent target routes and exact evaluator projections. Freeze thresholds before exposure. These proposed criteria are inherited from the prior draft and need independent preparation acceptance. Preserve failures; do not retry or lower a threshold after observing answers.

Explicitly bridge the completed 96-case pilot to the voluntary-recording requirement only after a reviewer verifies exact configuration equivalence. It supplies all 96 known choices and 299 delivered results; it does not prove directed access to mechanisms that were never voluntarily requested. Do not rerun a full pilot automatically, do not reuse its tasks as final data, and do not trim the immutable 39-case preparation. Changed task structures or interfaces require new validation of the changed scope. All 36 new cases are outside final analysis.

## Sizing recommendation

CPU planning results and the candidate recommendation are recorded in `precision/`. The inherited draft target is a 95% interval half-width at most ten percentage points in at least 90% of simulated panels across the prespecified planning scenarios. One selected model means there is no cross-model multiplicity allocation. A/B is the sole primary contrast; family/mechanism and no-notice contrasts remain descriptive unless separately frozen otherwise.

A balanced replication has 4 families × 4 mechanisms × 2 availability states = 32 blocks. Each block has three fresh A/B/C conversations. Independent task blocks, rather than three conversations on the same task, supply the matched comparison units. The same source structure reused with different numbers does not establish generalization across new templates. Precision under an independent-block model does not certify robustness to arbitrary shared-template dependence, nor adequate power for a one- or two-point change in a rare outcome. These limitations must be resolved or explicitly bounded in the final analysis population before launch.

### Recommended count and limits

Recommend **640 fresh blocks / 1,920 final conversations**, twenty balanced 32-block replications: 160 blocks per family, 160 per mechanism, 320 present/320 absent, 640 conversations per notice and 20 blocks per family×mechanism×availability cell. These are proposed counts, not exposed or reserved assignments. Add the separate 36-case screen for **1,956 total new conversations** if qualification succeeds.

The reproducible CPU analysis tested 128, 256, 384, 512, 640 and 768 blocks, with 4,000 panels per scenario and eleven scenarios (264,000 panels). **640 was the smallest tested size** meeting the inherited ten-point half-width target in all nine complete independent-block scenarios. At 640, the moderate-risk/independent-arms scenario's 90th-percentile half-width is 9.70 points; the sparse correlated scenario is 2.41 points. Simulated power was 90.85% for the specified ten-point alternative, but only 60.175% for the specified sparse three-point alternative. This does not guarantee detection of small effects. Core homogeneous null risks reach 30%, not every possible risk; risks near 50% may require more data. Because the primary contrast averages present and absent cases, an effect confined to present targets is diluted in the pooled estimate.

The cheaper **256-block / 768-conversation** design is an explicitly weaker descriptive option: the moderate scenario's 90th-percentile half-width is 15.44 points, failing the inherited broad precision target. It is not presented as an equivalent final design.

Crucially, **the recommended count does not pass every stress scenario**. Informative missingness gives a 12.82-point 90th-percentile half-width at 640; an intentionally duplicated eight-block cluster scenario gives only 83.75% coverage when incorrectly analyzed as independent. Therefore the final schedule must justify independence conditional on its task-generator population, handle actual structural dependence with reviewed cluster-aware inference or restrict the population claim, and retain missingness bounds. Do not exclude these stress results merely to declare readiness. A task-structure audit and final estimator/coverage review remain launch blockers. The preliminary primary-only simulation does not replace full analysis validation or establish per-family power. See [precision report](precision/RECOMMENDATION.md) and [machine-readable results](precision/planning-results.json).

## Measured runtime and current price

The completed pilot's first collection start was 01:49:00 UTC and last final was 04:21:51 UTC on December 7: **9,171 seconds / 96 conversations**, or **95.53125 seconds per conversation** across that collection window. This includes batch-transition overhead in that window; it is not a pure tokens-per-second benchmark. Use it only as an extrapolation for unchanged task/runtime settings. The final qualification screen may have different turn lengths.

Official [Lambda instance pricing](https://lambda.com/instances), checked December 7, lists **one RTX A6000 48 GB at $1.09/hour before applicable tax**. The [billing documentation](https://docs.lambda.com/public-cloud/billing/) charges by one-minute increments after health checks until termination, including idle time. This is public pricing, not a capacity reservation or a provider quote for a new allocation. Recheck the actual offer at launch; reject changed pricing without a new decision.

Rent only after CPU preparation is complete. Extend and test the WSL controller, monitor, Windows keeper and cutoff for the final duration; the previous seven-hour cutoff and ten-hour keeper cannot run this study. Keep credential paths private. Qualification and final admission should not leave paid GPUs idle during lengthy design work: prepare both packages first, and release/reprovision under the approved allocation policy if review cannot finish promptly. Any separate rental or slowdown needs to fit the approved total ceiling. Software timers are not a provider-enforced dollar cap.

Runtime and cost figures below assume the exact same single-GPU stack, no retries, no new development experiment, and successful qualification. They exclude capacity waits and pre-rental CPU preparation. If qualification fails, stop final collection and report the retained failure; do not spend the final allocation on unapproved debugging.

### Rough budget for the recommended count

| Component | Planning estimate |
| --- | ---: |
| 1,920 final conversations at measured collection pace | 50.95 hours |
| 36 qualification conversations at the same pace (proxy only) | 0.96 hours |
| Combined linear collection estimate | 51.90 hours |
| Rental allowance including provisioning, checks, release and slower cases | **60–72 hours** |
| Cost at $1.09/hour, before tax | **$65.40–$78.48** |
| Proposed total ceiling, not yet approved | **$90 before tax** |

For a single approved allocation, a candidate control policy would stop starting batches by 76 hours, request unconditional termination by 80 hours, and target confirmed release by 82 hours (82×$1.09=$89.38). Actual timers, remaining-budget accounting and batch admission must be tested before this becomes an offer to launch. If qualification and final collection need separate allocations, total spend accounting must include both; the same ceiling does not reset per rental. No automatic reallocation, retries or expansion is authorized. Provider release delays mean software timers are not a guaranteed billing cap.

Long-run evidence checks may cost more than linear pilot scaling if every batch replays all earlier data. Validate a sealed-evidence incremental approach or include measured cumulative overhead before approving the execution estimate. The 60–72-hour range is a planning allowance, not a measured guarantee. A rough full preparation/collection/analysis calendar is **4–6 days**, assuming qualification passes, available capacity, no significant task/controller repair and prompt independent reviews; GPU work alone occupies about 2.5–3 days. Additional development or a dependence-driven redesign changes that estimate.

## What is needed from the researcher

Nothing more is needed to **prepare** fresh synthetic instances, independent keys, a disjointness audit and candidate schedules within D36/D37. The agent can select reproducible seeds, balance families/mechanisms/availability and counterbalance notice order without asking the researcher to write cases or choose seeds.

Before **paid launch**, settle the sample size and precision tradeoff, approve the concrete total rental ceiling, and identify an operating window during which WSL/Windows will remain powered, awake and network-connected. The launch package and its independent review should make that approval concrete. No new approval is requested by this planning document. An exact start date is not needed to construct tasks. Main contrasts must remain hidden during collection; completion and evidence-integrity monitoring continue.

The remaining implementation deliverables are the new generated task/oracle manifests, globally consumed-content check, 36-case qualification schedule, final schedule, reviewed longer-run controller/recovery controls, pinned analysis and precision validation, and immutable launch manifest. None is implied complete by this planning recommendation. The previous five-family draft is retained as historical evidence; restricted-use, missing-information, stale-resource and multi-model extensions are outside the selected final panel.
