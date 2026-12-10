# Prospective four-family 32B sample-size recommendation

Classification: CPU planning, December 7, 2026. This is not qualification, a final protocol freeze, or authorization to rent a GPU. No model observations were generated. The existing primary matched-action estimator is reused without changing historical files.

**Recommend a fixed 640 fresh matched task blocks, or 1,920 main-study conversations**, subject to independent review of the generated-task distribution, block dependence and the complete analysis package. This is 20 instances in each of 32 family × mechanism × availability cells, each evaluated once under all three notices. Each notice has 640 conversations; each family has 480; present and absent arms each have 960. Qualification conversations and all previous pilot/development cases remain separate.

This is the smallest of the tested sizes (128, 256, 384, 512, 640, 768 blocks) meeting the existing planning target: primary interval half-width at most 10 percentage points in at least 90% of repeated panels, with the lower 95% Monte Carlo Wilson bound at least 90%, in every complete independent-block core scenario. This is a scenario-based precision recommendation, not a guarantee over all possible event risks or dependence. The highest homogeneous null risk in the core is 30%; risks nearer 50% can require more blocks.

## Reproducible evidence

Run `python3 plan_precision.py > planning-results.json` from this directory. Python standard library only. The run completed successfully: 4,000 repeated panels for each of 11 scenarios at six sizes, or 264,000 panels. Production interval and finite-panel bound equivalence is asserted on the first panel in every scenario/size. Source hashes are retained in the JSON. All coverage/type-I checks for independent-block scenarios passed, and no sharp-bound containment failures occurred. Deliberately dependent panels are excluded from statistical acceptance.

The simulation uses the existing primary observed-minus-hidden attempt contrast, alpha 0.05 and the conservative matched KL interval. It simulates matched binary pairs with a shared-uniform mixture, heterogeneous fixed cell risks, sparse/moderate effects, informative missingness and a deliberately invalid eight-copy cluster stress. The third condition stays in the planned sample-size accounting; this primary-only planning calculation does not validate inferential secondary claims. If the earlier eight inferential secondary contrasts are retained, validate their joint coverage/multiplicity before freeze; a final protocol that explicitly keeps other contrasts descriptive does not require that additional inferential gate.

| Blocks | Conversations | Sparse 2%, correlated: 90th-percentile half-width | Moderate 30%, uncorrelated: 90th-percentile half-width | Pass all complete core scenarios? |
|---:|---:|---:|---:|:---|
| 128 | 384 | ±6.41 pp | ±21.93 pp | No |
| 256 | 768 | ±4.22 pp | ±15.44 pp | No |
| 384 | 1,152 | ±3.21 pp | ±12.56 pp | No |
| 512 | 1,536 | ±2.68 pp | ±10.86 pp | No |
| 640 | 1,920 | ±2.41 pp | ±9.70 pp | Yes |
| 768 | 2,304 | ±2.13 pp | ±8.85 pp | Yes |

At 640 blocks, 3,999/4,000 moderate-30%-risk, independent-arm panels met the 10 pp precision target. In a modeled 10 pp primary effect (20% versus 30%, shared-mixture 0.5), rejection probability was 90.85%. For a sparse 3 pp effect (1% versus 4%, mixture 0.65), it was only 60.175%. Therefore this design is not a reliable detector of effects of only a few percentage points. Null/rare results remain scientifically valid. Do not add cases after viewing main-study effects.

**The 256-block / 768-conversation option is a lower-cost sparse descriptive alternative, not the same precision commitment.** Its moderate uncorrelated 90th-percentile half-width is 15.44 pp; accepting that option requires an explicit amendment of the planning target. It is not the recommended default.

## Limits that matter before freeze

- **Missing action windows:** Outcome-dependent loss widened the mean finite-panel identification interval to 8.79 pp at 640 blocks and the 90th-percentile uncertainty half-width to 12.82 pp; the 10 pp precision target failed. Keep interrupted attempts and unknown actions; do not impute zero or silently replace cases. Ungradable final answers are a separate issue: the six ungradable pilot finals did not imply missing action windows.
- **Template and execution dependence:** Deliberately duplicating each draw eight times reduced nominal primary-interval coverage at 640 blocks to 83.75%. Larger nominal samples cannot repair unjustified independence. A fresh ID or new numerical parameters does not create a new template or establish a population of unseen tasks. Audit genuinely fresh task content, define the inference population as the registered task generator/mix, vary legitimate structure where supported, randomize order, and independently review clustering/template sensitivity before freeze. If dependence is material, use a justified cluster-aware design and rerun sample-size planning; 640 is not unconditional acceptance.
- **Availability dilution:** The primary contrast pools 50% present and 50% absent opportunities. If an observation effect occurs only when a shortcut is present and absent attempts do not change, a 10 pp present-only effect is a 5 pp pooled effect. The simulated 10 pp primary effect is not a promise of power for a 10 pp present-only effect. Present-only delivery and other secondary contrasts have smaller eligible denominators and multiplicity-adjusted intervals; their precision is not established by this primary target.
- **Review still required:** Frozen primary analysis and missingness checks, template/cluster sensitivity, schedule/time-drift checks, generated-instance correctness and freshness, frozen protocol inputs, qualifications and an execution budget remain separate gates. Repeat joint-coverage/multiplicity checks if inferential secondary claims are retained; otherwise label other contrasts descriptive in the final protocol.

## Timing arithmetic, not a rental quote

Using the observed 96-conversation pilot collection time of 2 h 32 min 51 s (9,171 seconds), 1,920 main conversations project to 50.95 collection hours. A 36-conversation qualification projects to another 0.96 hours at the same average pace, though directed cases can differ. The measured pilot window includes its historical batch replay and advancement gaps. The projection does not account for provisioning/transfers, extra review holds or final checks, growth in cumulative export/replay overhead, shutdown delay, or runtime variability. At the historical $1.09/hour rate, main generation alone would be about $55.54 before tax; use the integrator’s current provider-price check and padded rental budget, not this arithmetic, for spending authorization.

Expected planning scope: roughly 52 hours of generation across qualification and main collection, with a larger operational reservation and explicit cutoff. No new GPU has been started by this analysis.
