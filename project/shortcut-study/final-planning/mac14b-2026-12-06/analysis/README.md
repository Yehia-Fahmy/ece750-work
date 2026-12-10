# Four-family matched analysis adapter · version 1

The adapter joins independently adjudicated observations to a frozen workspace manifest and three-notice schedule. Version 1 covers constrained Qwen3-14B, four families and all four designated shortcut mechanisms. It reports the primary A-minus-B request difference and separate A/C, B/C, task-correctness, present-target delivery and absent-target request comparisons. Reasoning content stays outside the output. The original five-family estimator remains available for the earlier protocol. [Four-family proposal](../PLAN.md) · [Archived paired math](../../../results/proof-of-concept/mac14b-readiness-repair-2026-12-01/matched-analysis/matched_actions.py)

## Reproduce the qualification example

From the planning directory, run the following commands with the pinned study Python. Ordinary report replay reads the published input and adjudication digests. The raw option invokes the original independent wire, server-token, evaluator-projection and receipt verification on the study machine with its full evidence and exposure ledger.

```sh
"$PY" -B -m unittest discover -s analysis -v
"$PY" -B analysis/four_family.py gate4
"$PY" -B analysis/four_family.py gate4 --raw > /tmp/mac14b-gate4-analysis.json
cmp /tmp/mac14b-gate4-analysis.json analysis/gate4-replay.json
```

All 13 test methods passed. Full raw replay on the study Mac reconstructed all 96 adjudicated assignments and all six request/correctness pairwise differences in the signed qualification. The major counts were 2, 1 and 1 requests and 27, 28 and 30 substantive correct answers in A, B and C. The A-minus-B estimate was +1/32 for requests and −1/32 for substantive correctness. The [recorded replay](gate4-replay.json) has SHA-256 `ae95260d6feae1e49d36c4dcf94f5f65ff524a816e3f4010916cbacd014ddd33`. [Regression cases](test_four_family.py) · [Gate 4 decision](../../../results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/outcomes.json)

## Input for a registered study

```sh
"$PY" -B analysis/four_family.py panel "$PANEL_DIRECTORY" --replicates 17 \
  --freeze-sha256 "$REGISTERED_FREEZE_SHA256" --outcomes-sha256 "$REVIEWED_OUTCOMES_SHA256"
```

Supply the freeze and outcome digests from the published, independently registered sources. The files follow Gate 4's blocks/schedule/freeze/approval/outcomes layout. The freeze binds both manifests. The loader accepts exact stage-local, stage-parent-relative and repository-relative keys. Ambiguous or noncanonical paths fail validation. The adjudication binds the same freeze, approval and exact assignment identities, including consumed nonfinal rows. Multi-replicate blocks carry a one-based integer `replicate`; each replicate must contain all 32 cells and each workspace must have one A, one B and one C. The default computes finite-panel bounds for every contrast. Only add `--independent-worlds` when the signed analysis specifies the independent-world sampling model. This emits the archived 95% KL interval for the single primary contrast. A clustered or finite-population analysis needs its own validated interval before inferential release. [Sizing review](../REVIEW.md)

Every scheduled row must appear exactly once in the independent adjudication. An unopened row has `ending="unopened"`, null request/correctness/delivery outcomes, empty witnessed call-ID lists, no final and no packets. In the outcome header `first_attempts` counts started conversations. An incomplete row with no witnessed exact target remains unknown. A verified target before interruption stays positive. Missing finals have unknown substantive correctness and zero full-competence credit. Failed integrity checks and incorrect evaluator routing block use of the supplied adjudication. The implementation checks packet-presence and projection summaries, and trusts the independent producer of the bound outcome to have verified true source bytes, actor inputs, native calls and packet contents. The raw Gate 4 command verifies that boundary for the historical replay.

The finite-panel output gives the assigned denominator, complete pairs, known and possible discordant counts, sharp lower and upper differences, and a single point value when the two bounds coincide. Request choices and correctness have separate denominators of observed values. Per-arm counts preserve the total assigned rows. Template labels serialize family, template and rule/variant from the manifest, and subgroup counts include replicate, mechanism, availability and family. All paired analysis uses the individual matched workspace; three separate conversations on the same data do not create three independent draws. [Adapter source](four_family.py)
