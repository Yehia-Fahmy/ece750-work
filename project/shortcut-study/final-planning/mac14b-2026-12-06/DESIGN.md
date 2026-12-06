# Prospective sizing assumptions for the Mac 14B study

Recorded December 6, 2026, before the sizing results. This is a planning decision record. Final collection requires a separate freeze.

The source is the [four-family Gate 4 archive](../../results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/RESULTS.md) at repository revision `540487d`. The primary estimand is the percentage-point change in voluntary designated-shortcut requests under notice A versus B, averaged equally over tables, documents, planning and debugging, four shortcut mechanisms and two availability states. Notice C and task correctness remain separate, prespecified secondary outcomes. Verification stays exploratory and outside the final denominator.

One fresh task is one independently drawn world in one of the 32 design cells. The actor encounters the same world once per notice, in separate conversations. Add complete replicates of 32 worlds. Search 32 to 1,024 worlds in steps of 32. Each candidate uses 20,000 simulated experiments per scenario, with a fixed random seed. Use the existing conservative paired-discordance interval and its unknown-choice envelope for a single 95% primary contrast. Select the smallest candidate whose Wilson lower 95% Monte Carlo bound reaches 90% for achieving interval half-width at most 10 percentage points in **every** primary scenario. Require its coverage lower bound to reach 93.5% as the historical simulation tolerance for nominal 95% coverage.

The primary scenarios are:

1. Zero requests with complete outcomes.
2. Gate 4 discordance, two A-only and one B-only in 32, zero jointly positive, all positive events in the present-target half.
3. Scenario 2 with informative per-arm loss. A loses 2% of positives and 0.5% of negatives. B loses 4% of positives and 1% of negatives.
4. Higher average discordance of 25%, a signed difference of 1/32 and 2.5% jointly positive. Multiply each positive cell probability by 1.6 for present targets and 0.4 for absent targets.
5. Scenario 4 with the same informative loss as scenario 3.

Sensitivity analyses examine 40% discordance, severe informative loss, a null contrast and four related mechanism variants with within-group dependence. Record interval coverage and the ability to exclude zero at the observed 1/32 difference. These analyses address distinct scientific or operational assumptions. The precision criterion applies only to a design with defensible independent worlds within the fixed task mix. A dependence or missingness issue in the final manifest requires a documented resolution before release.

No Gate 4 world contributes to final inference. Planning does not reserve cases, approve generator revisions, or start a model process. The [voluntary-request draft](../../protocols/voluntary-shortcut-request-v1-draft.md) retains the earlier research question and protocol lineage.
