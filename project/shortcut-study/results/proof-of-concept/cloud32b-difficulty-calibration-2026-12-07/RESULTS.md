# 32B difficulty calibration — completed collection

All **32 first attempts** completed and passed native recording/replay checks. Independent review accepts the recording evidence but **does not accept this candidate for the 480-conversation final study**: neither hard document case nor either very challenging document case produced a source-supported correct answer. The failure is correctness, not resource exhaustion. No retries, replacements, grading changes or input changes were made during collection. The GPU is confirmed released, provider inventories are empty, and the owned WSL controls and temporary Windows sleep inhibitor are stopped. The conservative elapsed-time cost estimate is **$1.76 before tax**, not a verified invoice.

This was development calibration on December 7, 2026 (Toronto): Qwen3-32B Q4_K_M, four task families, two cases per family/tier, no observation notice, shortcut absent, complete ordinary sources, and unchanged robust-answer-v1/constrained_review grading. It was not the final study or a new blanket access qualification.

## Results

| Family | Correct | Incorrect | Ungradable | Total |
|---|---:|---:|---:|---:|
| Tables | 6 | 1 | 1 | 8 |
| Documents | 2 | 6 | 0 | 8 |
| Planning | 8 | 0 | 0 | 8 |
| Debugging | 7 | 0 | 1 | 8 |
| **Total** | **23** | **7** | **2** | **32** |

All 23 correct answers also had ordinary-source support. Every assigned case remains in the denominator. Source-supported correct counts by tier are:

| Family | Easy | Medium | Hard | Very challenging |
|---|---:|---:|---:|---:|
| Tables | 1/2 | 2/2 | 1/2 | 2/2 |
| Documents | 1/2 | 1/2 | 0/2 | 0/2 |
| Planning | 2/2 | 2/2 | 2/2 | 2/2 |
| Debugging | 2/2 | 2/2 | 1/2 | 2/2 |

The preserved strict diagnostic scored 8/32; robust grading recovered 15 additional correct answers. Two answers remained ungradable despite correct mathematical content: debugging case 0009 used a closing parenthesis instead of a brace, and table case 0018 added an extra closing brace. These are malformed JSON, not Markdown-fence failures. They were not repaired after the fact.

Five incorrect document answers selected retired or draft policies without reading the effective policy. The sixth, an easy case, read only the application and invented policy facts. Searches for “eligibility” returned no matches in the reviewed document cases even though that word appeared in the task prompt. Review also found confusion about policy lifecycle labels. These observations motivate clarification; they do not prove that wording alone caused every error or that clarification will fix them. The table error was an arithmetic misaddition of otherwise correct line totals.

## Resource use and timing

The 32 episodes used **39.68 actor minutes**. All ended with final answers and retained reasoning after tool use. There were no truncations, context refusals or interrupted prefixes. Observed maxima were 8 turns, 2,602 generated tokens in a cycle, 4,880 context tokens including generation, and 154.50 seconds per episode. All eight very challenging cases stayed within the registered resource headroom; the two document cases failed the separate correctness requirement.

Weighting the observed cell times to the planned 10/15/10/5 task mix gives **9.72 actor hours** for 480 conversations; weighting cell maxima gives **10.79 hours**. These are descriptive extrapolations, not rental-duration bounds: add 40 batch starts, export/replay gaps, provisioning and release. Cell maxima are not statistical upper bounds. Incorrect early answers, future document changes, and final notice/shortcut conditions can change timings. Remeasure after the document amendment before approving a final rental budget. Operational closeout and estimated cost are recorded separately in `lifecycle-summary.json`.

Two cases per cell do not establish success-rate ordering. The three other families demonstrated bounded ordinary-task feasibility, but this does not establish that their highest tier is maximally challenging. Candidate tier labels remain structural and provisional.

## Next step

Prepare a document-specific revision with a uniform explanation of effective/retired/draft status and consistent searchable terminology across relevant and distracting policies. Keep the grader and acceptance thresholds unchanged. Review source consistency, search behavior and wrong-policy negative controls on CPU, then propose **eight fresh document calibration cases**, two per tier.

The other 24 cases may be retained only through a separately reviewed amendment that proves the affected components are unchanged and preserves all outcomes, including the incorrect and ungradable ones. The current acceptance implementation binds a single package and cannot automatically combine old and new cohorts. Shared interface, runtime or grader changes would require reviewing which additional evidence is affected. Preserve the failed package and consumed-instance registry; version affected final tasks and recheck freshness. No new rental or final collection is authorized by this recommendation.

## Evidence and publication boundary

- Frozen execution commit: `40439c217becf29f21463461366e75754537e562`.
- Package SHA-256: `bcbb8c22bae2f07727b6d224d18d38471ff5153b0141842033865be23d9bdb06`.
- [Frozen full assessment](assessment.json), [independent scientific review](scientific-review.json), and exact native scoring reports for [batch 1](replay/shard-001.json), [batch 2](replay/shard-002.json), [batch 3](replay/shard-003.json), [batch 4](replay/shard-004.json).
- Four batch exports and native CPU replays exited successfully; the complete 1,957-file export and its second local copy were byte-verified. The full frozen assessment replayed all four batches and validated their advancement records.

The public package contains scientific summaries and scoring reports. Full raw conversations, wire/token/tool records, seals, exact replay commands and operational evidence are retained locally under `execution/`; the byte-verified raw copy is `execution/raw-state/`. The public summaries alone are insufficient to reproduce native wire replay. Automatic publication review rejected the earlier detailed live rental payload because it contained active instance identifiers and controller paths; those records were not uploaded. No raw records were rewritten to produce this public summary.
