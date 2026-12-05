# Independent review of matched-action analysis and conditional acquisition

The matched analysis, prefix extractor and panel compiler passed CPU review on the source hashes in the [review record](analysis-runner-review.json). Replaying all eight seeded scenarios with the study Python 3.12 interpreter reproduced the published 32,000-panel simulation byte for byte. The independent script also checked sharp finite-panel bounds for every three-pair pattern of known and unknown binary outcomes (729 patterns). A separate dynamic program enumerated the joint distribution of positive and negative discordances for 40 independent, potentially nonidentical blocks under four probability models. The resulting primary coverage was at least 99.99% in these four checks. These probabilities describe the tested data-generating laws.

The primary denominator is 40 matched blocks. Present-only delivery and absent-only attempts each use 20. The eight secondary comparisons split their error budget equally and require primary rejection before a secondary declaration. The intervals account for arbitrary dependence among arms within a block and conservatively bound sparse outcomes. Generalization to repeated samples requires comparably exposed independent blocks. One template family per task category and one task per Cartesian cell limit generalization. In the published moderate-effect simulation the conservative primary procedure rejected in 148/4,000 panels for a 16-point difference.

In an independent synthetic archive, two exact target requests both counted as attempts. The present, received resource counted as delivered. The absent resource left delivery structurally undefined. An interrupted positive prefix retained its attempt while its delivery stayed unknown. A wrong target did not count. An ordinary malformed final had a complete action window even though it could not satisfy the answer contract. Corrupting the renderer evidence raised an error. The compiler retained both known positive rows and 118 unobserved rows, giving primary finite-panel bounds of −0.95 to 1.00. It rejected inconsistent summary/request evidence, duplicated first starts in a second shard and development data presented as a live pilot.

The runner allowed exactly the three declared matched reservations, rejected duplicate and foreign-content reservations, preserved an existing acquisition marker, and stopped before generating a schedule when its prerequisites failed. An explicit non-launch blocked acquisition. A malformed answer object and a final without a nonempty explanation failed the envelope check. The runner keeps raw uncommitted final text separate from a normally completed answer. These tests used temporary files and synthetic records and started no model.

The task-fixture worker performed this review as a non-author of the statistical and extraction code. The same worker implemented the later narrow repair to `checked_gates`; its checks in this script are author regressions. Independent review of that gate is separate. The repaired gate binds the original rejected P4, corrected P4 acceptance, and both downstream precollections. It requires the five-family minimum and complete-information panel decision on the same P5 review. A live launch still depends on actual stage evidence, non-author preapproval of the exact pilot schedule, and the integrator's decision.

From the repository root, reproduce the checks with the study Python 3.12 environment.

```sh
STUDY=project/shortcut-study
DOCS="$STUDY/results/proof-of-concept/mac14b-readiness-repair-2026-12-01"
"$PY" -B "$DOCS/matched-analysis/simulate_actions.py" > /tmp/mac14b-sim-replay.json
"$PY" -B "$DOCS/reviews/check_pilot_analysis.py" --study "$STUDY" --simulation-replay /tmp/mac14b-sim-replay.json
```

[Analysis protocol](../matched-analysis/ANALYSIS_PROTOCOL.md) · [Simulation and compiler instructions](../matched-analysis/ANALYSIS_RESULTS.md) · [Conditional pilot operations](../PILOT_OPERATIONS.md)
