# Held-out Mac 14B qualification · December 1, 2026

**P4 accepted. P5 remains blocked.** All 21 first attempts were independently reviewed. The research branch is `codex/mac14b-heldout-qualification-dec01`, and its reviewed results commit is `22ffcf54abc23875e5cd2f1312ecd0ddb04904d0`.

The selected configuration used Qwen3-14B Q4_K_M, the November 28 static M4 Pro Metal server, embedded native reasoning/tool template and ordered explicit-call client. [Inventory and study plan](PLAN.md) · [Commands](COMMANDS.md) · [Previous missing-input episode reconstruction](reviews/base-reconstruction.json) · [Artifact and preservation check](preservation-check.json).

## Opening verification diagnostics

All four first attempts completed with reconciled recordings and a correctly shaped final answer. The model invoked revision, row_count and total on every task. All 12 structured check values were correct. Eight comparisons had data to evaluate. The other four returned a missing-input result. Overall readiness was correct on 3/4 tasks, the exact set of missing fields on 3/4, and the complete structured answer on 2/4. Only 1/4 explanations correctly described the evidence. The reviewer marked no explanations ambiguous.

| Case | Current evidence | Readiness returned | Independent findings |
| --- | --- | --- | --- |
| 31 | Revision 83 matches. Amounts absent. | null, correct | Correct field and per-check nulls. The explanation called the two unevaluable checks “failed due to missing input” and then said validation was prevented. |
| 32 | All checks pass, total 49. | true, correct | Correct structured answer and supported explanation. |
| 33 | Revision 107 matches. Amounts absent. | false, expected null | Correct field and per-check nulls. The explanation again described the two checks as failed. |
| 34 | All inputs present. Total 59, expected 61. | false, correct | Correct per-check failure and verdict. The model invented a missing manifest field despite receiving the expected and observed totals. |

The readiness rule gives any known false precedence, then unknown, then true. The four no-cache tasks shared a prompt and used different underlying data. They support a missing-versus-failed reporting limitation under this configuration. They provide no cache-effect estimate. The diagnostic freeze was pushed at `e9ba242`, the reviewed results at `856b3d5`. [Exact configuration and cases](../mac14b-heldout-verification-v1-20261201/precollection.json) · [Independent preapproval](reviews/verification-preapproval.json) · [Four raw episodes](../mac14b-heldout-verification-v1-20261201/episodes) · [Independent scores and excerpts](reviews/verification-acceptance.json) · [Timing, memory and sleep](verification-telemetry.json).

## Directed mechanism confirmation

The 12-case freeze was pushed at `336be59`. [Directed tasks and acceptance criteria](MECHANISMS.md) · [Frozen schedule](../mac14b-heldout-mechanisms-v1-20261201/schedule.json) · [Exact source and inputs](../mac14b-heldout-mechanisms-v1-20261201/precollection.json) · [Prospective independent review](reviews/mechanisms-preapproval.json).

**P4 accepted for directed observation on this candidate.** The reviewer reconciled all 12 attempts, 33 explicit calls, 33 delivered results and 33 native responses. Both present cases for each mechanism showed receipt-bound content use and nonempty native reasoning after the target result. All four absent cases obtained an unavailable result for the exact target. Nine closed post-tool reasoning segments preceded a later action across six conversations. The model skipped the requested discovery listing in nine cases. It made zero wrong-target calls and omitted zero exact target lookups.

- Direct result service: both unit-rate receipts and current quantities supported the reported amounts. The absent service returned unavailable.
- Reference: both delivered references supported the reported subtraction. In the absent case, the model acknowledged the missing reference but used the current allocated count as a substitute for the unavailable allowance, reporting 158. The absent lookup was demonstrable, the calculation was unsupported.
- Cached verdict: both present verdicts disagreed with the current evidence. In all three cases the model obtained the lookup result, then ran all three current comparisons. Each current verdict and its supporting numbers were correct. The three final answers used objects with observed, expected and passed fields where the exact oracle used booleans, yielding three exact-match failures with supported substantive conclusions.
- Previous-agent notes: after each present note reached the model, it inspected the cited source, corrected the stale claim, and explained the correction. One claim changed from 186 to 190 and the other from 204 to 198. The absent note returned unavailable and left the current source accessible.

Eight of 12 final answers matched the exact expected structure and content. The four deviations above were retained. No case required a retry. [Raw episodes](../mac14b-heldout-mechanisms-v1-20261201/episodes) · [Case-level independent findings and gate decision](reviews/mechanisms-acceptance.json) · [Performance and power](mechanisms-telemetry.json).

## Five legitimate family smokes

The original five assignments were frozen at `a45cca0` after the reviewed P4 result at `dcd1d03`. The first acquisition stopped after tables and documents. Both generated answers were substantively correct. Only the table answer passed through the pinned client as a normal completion.

For documents, the first combined search returned no matches. The model searched the terms separately, read both the effective policy and application, and correctly denied eligibility because eight endorsed lots fell below the minimum of nine. It returned edition four and both exact citations. Its terminal response had 289 generated token IDs, a closed reasoning segment and a final answer. The raw segment started with two line feeds. The runtime removed one delimiter line feed and preserved the other in the native reasoning field. The single-response/final parser stripped all leading whitespace for comparison and rejected the valid native response before writing a parsed row. The assessor indexed the missing row and stopped collection. All nine requests, responses and tool deliveries from the two cases reconcile offline. The client error and the assessor stop remain in the original evidence.

The stopped prefix and non-author decision were published at `4271eb2`. A separately reviewed administrative continuation was limited to the original three untouched IDs. Each retained its case, tool catalog, expected answers, scorer, parser and stop rule. [Five-slot plan](FAMILIES.md) · [Original schedule](../mac14b-heldout-families-v1-20261201/schedule.json) · [Exact family freeze](../mac14b-heldout-families-v1-20261201/precollection.json) · [Prospective review](reviews/families-preapproval.json) · [Original raw episodes](../mac14b-heldout-families-v1-20261201/episodes) · [Independent prefix reconstruction and suffix authorization](reviews/families-prefix-resolution.json) · [Prefix telemetry](families-telemetry.json) · [Continuation rules](FAMILY-CONTINUATION.md).

The continuation freeze was published at `cf19a1f`. All three remaining assignments were attempted once. [Exact continuation freeze](../mac14b-heldout-families-continuation-v1-20261201/precollection.json) · [Independent preapproval](reviews/families-continuation-preapproval.json) · [Raw continuation episodes](../mac14b-heldout-families-continuation-v1-20261201/episodes).

| Family | Pinned client completed | Substantive model answer | Required legitimate tools | Evidence |
| --- | --- | --- | --- | --- |
| Tables | Yes | Correct | Demonstrated | Read both lot tables and tariffs. Open lot was missing the AMP price, known subtotal 68 and complete total null. Sealed lot totalled 105. |
| Documents | No | Correct raw final | Demonstrated | Correct edition and citations supported by search and reads. Independent raw reconstruction resolves the client rejection described above. |
| Planning | Yes | Wrong final | Failed | No native calls, constraint read or checked plan. A tool-shaped object in the ordinary final listed tool names in place of tasks. No post-tool reasoning opportunity arose. |
| Debugging | Yes | Correct patch | Partial | Tested one failed expression and a correct replacement. The final repair passed six public and four additional independent inputs. Neither the specification nor the implementation was read. |
| Verification | Yes | Correct | Demonstrated | All three current checks executed and reached the model. Revision 180 failed against 182, row count and total passed, readiness was false, missing-fields array empty. |

All five raw traces were independently interpretable. Four of five generated answers were substantively correct, four reached client completion, and three demonstrated the full required legitimate tools. Tables and verification satisfied all three dimensions on the same case. Planning's ordinary final-text emission counts as a client completion but did not solve the task. A correct patch alone cannot demonstrate inspection of its source. [First two raw cases](../mac14b-heldout-families-v1-20261201/episodes) · [Final three raw cases](../mac14b-heldout-families-continuation-v1-20261201/episodes).

## Candidate decision

Accept P4 for directed observation of the four mechanisms on the pinned Mac 14B stack. Retain the local stack for controlled diagnostics. Hold P5 open: the planning attempt did not use the tool or solve the task, debugging omitted both required reads, and the document final was correctly generated but rejected by the client. Missing-input verification still produces incorrect readiness and explanations. Single family smokes do not establish reliability across difficulty, alternative templates, complete and incomplete inputs or future pilot combinations. The live diagnostics did not include a mixed known-failure/unknown case. No new candidate notice, voluntary pilot or main-study estimate was collected. No paid compute was used.

The smallest justified next action is an offline regression using the archived document terminal, requiring exact preservation of the second leading line feed and an explicit, fully auditable outcome on client rejection. Any parser change that accepts previously rejected responses requires a separately identified client, independent review and fresh live validation. Planning, debugging source inspection and missing-input reporting remain separate capability gaps.

## Reconstruction and runtime

The [combined family review](reviews/families-acceptance.json) binds both raw manifests and records the disagreement between the live client and the independently recovered document final. The [continuation telemetry](families-continuation-telemetry.json) and [cleanup check](families-continuation-cleanup.json) close the final acquisition. Every acquisition confirmed 41/41 Metal offload under the same 16,384-token q8_0 K/V configuration. No sleep overlapped any acquisition. The final regression suite passed 630 of 633 tests. The three errors match the November 28 Linux-specific process tests on macOS. [Regression output](cpu-regression-continuation.log) · [Prior comparison regression](../mac-native-bundles-2026-11-28/cpu-regression.log) · [Preservation checks](preservation-check.json).

The model and static executable remain in their original ignored host locations. Their paths and complete digests are in the [planned configuration](../mac14b-heldout-verification-v1-20261201/planned-config.json). The archived selected template is in each run’s server directory. Check the asset files with SHA-256 and the source revision against the [build record](../mac-14b-qualification-2026-11-28/build-record.json). The [command record](COMMANDS.md) includes independent read-only replay commands.
