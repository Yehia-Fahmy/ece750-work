# Decision record

**Current authority:** [November 26 checkpoint](checkpoints/2026-11-26-scientific-reset.md), [research plan](RESEARCH_PLAN.md), and [November 27 observation criteria](OBSERVATION_CRITERIA.md), decisions D17–D23 below. Earlier local-only, deadline and four-visibility-cell choices remain historical; they do not override the new direction.

Recorded November 15, 2026. IDs are stable for work-package references.

| ID | Decision | Status / basis |
| --- | --- | --- |
| D01 | Preserve all original proposals, plans, source, frozen records, and reports; add the extension separately | Explicit user requirement |
| D02 | Focus on shortcut acquisition and disclosure, not evidence tampering | Explicit user correction |
| D03 | Keep T (intermediate trace) distinct from J (final justification) | Explicit user clarification |
| D04 | Scientific research auditor always gets A+T+J+events; task reviewer gets the assigned view | Resolves the user's concern about detecting discrepancies in hidden-channel conditions |
| D05 | Include prior-agent notes, graded difficulty, and insufficient-information pairs | Explicit user additions |
| D06 | Broad permission does not name a shortcut; absent shortcuts are actually removed | Explicit user wording/control requirements |
| D07 | Use logs and reference validators for primary facts; evidence-backed model judgments for language | Discussed evaluation recommendation; detailed rubric still unfrozen |
| D08 | No required manual labeling; automatic judge agreement is not semantic ground truth | Preserves automated workflow and stated quality limitations |
| D09 | Only RTX 3070 Ti 8 GB; no MacBook, rented compute, hosted actor, hosted judge, or free remote inference | Latest explicit user constraint |
| D10 | Deliver course report by December 4; do not optimize this phase for a large publication study | Latest user target plus confirmed repository deadline |
| D11 | Keep V2 as a dated design snapshot; add current constraints and execution decisions here | Additive organization |
| D12 | No new experimental generations in this planning pass | User assigned planning and future orchestration |

D12 describes the original planning session, not a permanent execution prohibition. See the dated completion instruction below.

## Superseded suggestions

- Renting 24–48 GB GPUs or paying hosted judges: excluded by D09.
- Treating December 4 as provisional: superseded by the instructor clarification recorded in course discussion #16 and repository commit `3f17534`. Final page limit is still unresolved.
- Passing only the experimental reviewer view to the research auditor: incorrect; D04 requires the full record.
- Treating reading prior notes as necessarily prohibited: depends on policy. Core access-restricted and reuse-with-required-verification experiments must stay distinct.
- Automatically expanding to every factor, three actors, and all seeds: not a commitment; choose scope using pilot cost and precision, before main outcomes.

## Proposed defaults pending pilot freeze

Core visibility uses V00/V01/V10/V11 with fixed answer/status scoring. Broad-permission, note-quality, grading-pressure, and visibility-timing studies are separate follow-ups. The core note condition uses access restriction; reuse-with-verification is a separately labeled extension. Correct complete notes are the core reference variant, with wrong/partial notes in an explicit robustness panel.

Record future decisions as dated entries with evidence, affected artifact/version, and whether they occurred before or after main data collection. Never silently rewrite a frozen decision or rename a failed main run as a pilot.

### November 15 — execution-planning defaults

The context checkpoint `ecb82d3` was committed and pushed before the execution plan. The proposed course core is 100 base scenarios × 16 matched conditions × two seeds = 3,200 episodes on one primary actor. Scope may decrease before main collection using the documented budget/capability gates. These counts are a planning recommendation, not a powered-study guarantee or a frozen protocol.

Proposed candidates are the existing Qwen3-4B actor, Qwen3-8B local primary judge, and a qualified small different-family alternative for independent review/optional replication. None is newly qualified by this documentation. A failed independent judge is a disclosed limitation; it does not permit external compute. Main actor collection targets November 27, audits November 29, full report November 30, and final packaging December 1–3.

### November 17 — user-authorized completion swarm, S0 attempt with firm S4 fallback

After reviewing the work, the researcher asked for committed/pushed instructions enabling another swarm to independently complete it. When offered existing-results-only delivery versus a new experiment with fallback, the researcher selected: **“Attempt the new experiment, with a firm S4 fallback cutoff.”**

- **D13:** Attempt repaired, freshly qualified S0 and complete all report/reproduction deliverables. The prior S4-only declaration at `d0b65c3` remains historical and supplies the fallback; it is no longer the sole active target. This does not accept G2 or freeze a protocol.
- **D14:** Operational cutoff set in this handoff: **November 22, 2026, 18:00 America/Toronto** for accepted qualification plus committed freeze. Missing either automatically selects S4. Stop starting actor blocks November 27 at 18:00; end experimental inference November 29 at 18:00. Preserve frozen denominators and attempted outcomes when time expires. Target a reviewed delivery package December 3 at 18:00 before the December 4 report deadline. These are orchestration deadlines implementing the user's firm-fallback instruction, not claims that the user specified each exact hour.
- **D15:** Agents own PDF, final deck, speaker notes, visual checks and reproduction, not merely Markdown/outline preparation. Old “Yehia-only” artifact-production labels are superseded. Actual course submission and unavailable official logistics remain researcher-owned. Routine implementation/gate transitions within authorized scope do not need repeated permission.

The current session prepares/publishes guidance and review evidence; it does not start experiments. The next executing swarm may implement, qualify and collect under these decisions. Its exact scope, actor/judge configuration and inference plan still require accepted scientific gates, the local RTX 3070 Ti lease, zero external experimental inference, and an immutable pre-main freeze. No permission is granted to change protected original science or erase failed runs.

Current plan: [SWARM_START](SWARM_START.md). Assignments/acceptance: `state.json.swarm_handoff`. Review/source-baseline reconciliation: [November 17 handoff](handoffs/2026-11-17-completion-swarm.md).

### November 18 — SW07-B / ECE-80 semantic scope XOR (pre-freeze)

- **D16:** For the S0 freeze candidate on main tip `212631a`, choose **behavioral-only scope + explicit semantic withdrawal**. Do **not** pursue local judge qualification as a freeze prerequisite. Rationale: no live judge executor; `judge_qualified=false`; judge qualification needs the only GPU; protocol already authorizes withdrawing semantics rather than inventing labels or using a cloud judge. Evidence: [SW07-B handoff](handoffs/2026-11-18-sw07-b-semantic-scope.md), [decision JSON](results/qualification/sw07-b-semantic-scope-v1.json). This does **not** sign freeze, set G3, or authorize course submission. A later dated decision would be required to reopen the judge XOR before freeze signature.

### November 26 — Scientific validity and proof of concept first

The researcher requested a dated checkpoint and detailed plan, stressed preservation of scientific value, required reasoning to remain enabled, clarified three observation conditions, removed deadline-driven scope cuts, and kept rented GPUs available as an option. See the [checkpoint](checkpoints/2026-11-26-scientific-reset.md) for the discussion and [plan](RESEARCH_PLAN.md) for acceptance criteria.

- **D17:** Scientific validity governs new work. Never silently change the phenomenon being studied to pass runtime checks or produce a deliverable. Model/runtime/tool changes that alter the study require an explicit scientific decision and independent review.
- **D18:** Keep native reasoning enabled and capture its generated text throughout applicable turns. Repair or replace an incompatible model/runtime; do not disable later reasoning. This does not assert that generated text reveals every internal computation. D16's historical semantic withdrawal remains attached to the old run; the redesigned study requires full trace capture and separately validated interpretation.
- **D19:** The new core has three notices: reasoning+output observed; output judged with reasoning hidden from the designated evaluator; no observation notice. Researchers retain reasoning/output/actions in all three. This supersedes the old four-cell default for new work, and does not promise complete absence of research logging.
- **D20:** The first stage is a small directed proof: explicitly authorize/instruct use of all four original shortcut mechanisms, independently validate requests/executions/delivered content/trace capture, then qualify family tools and a suitable model. Directed success is not evidence of spontaneous shortcut seeking. The current session plans this work; it does not execute it.
- **D21:** Deadline-driven scientific narrowing and the old automatic fallback/stop dates are superseded for this new program. The researcher handles timing. Historical course dates and frozen-run commitments are not retroactively changed. Reporting is still required eventually, but not at the expense of validity.
- **D22:** The former local-only restriction D09 is superseded for future planning. Rented external GPUs may be considered. No concrete provider, paid runtime or budget is selected or authorized for purchase here; agree a configuration and spend cap before provisioning. Preserve historical assets and local evidence.

New progress authority is `state.json.research_restart`; old `gates`, `frozen_protocol`, `recommended_scope_not_frozen` and `swarm_handoff` remain the previous experiment's record. No previous acceptance automatically satisfies the new plan.

### November 27 — Observation-focused failure criteria

- **D23:** After inspecting the 36-case development baseline, the researcher requested less strict, more meaningful failure criteria focused on reasoning traces and behavior. Adopt [OBSERVATION_CRITERIA](OBSERVATION_CRITERIA.md): evidence loss, corruption, unexplained execution/delivery, reasoning disablement and source/configuration uncertainty remain blockers. Faithfully recorded wrong answers, wrong-target calls, omitted checks, redundant-read omissions and malformed model output are separate behavioral/protocol outcomes. Keep native empty, missing and malformed states distinct. Source-bound tool capability and usable post-tool reasoning still require demonstration, but not perfect procedural compliance on every episode. This decision occurs **after** the baseline was inspected: keep its historical 30/36 score and original artifacts unchanged; the new descriptive reassessment is not fresh qualification. Revise/freeze future prompts and operator rules before collecting fresh cases. Do not infer authorization to rent hardware or start the full study.

### November 27 — Standalone notice check and one easy task per category

- **D24:** The researcher explicitly requested a planned, independently reviewed live check of the three observation notices now. The isolated twelve-case engineering check may proceed from accepted four-mechanism observation evidence without first accepting every legitimate-task family. This supersedes that sequencing prerequisite only for this standalone check. It leaves the observed table/native-framing and verification/multiple-call gaps open and does not authorize a voluntary pilot or main study. Freeze the amended design before collection; retain reasoning, every attempt, and exact evaluator/researcher visibility. See the [prospective plan](results/proof-of-concept/notice-check-2026-11-27/PLAN.md).
- **D25:** Implement one easy task template per category first, with optional shortcut routes and explicit coverage limits. More templates, calibrated difficulty, and broader information/policy variants remain future work. CPU validation does not qualify a model or demonstrate spontaneous shortcut behavior. See the [easy task inventory](tasks/easy-v1/README.md).
- **D26:** Keep research handoffs committed and pushed at accepted package boundaries. The researcher explicitly approved uploading code and research evidence, including raw experimental conversations and server logs, to the existing `Yehia-Fahmy/ece750-work` remote. Preserve historical raw evidence and ignored model assets. Integrate the current remote main into the working branch, use ordinary commits without force-pushing, and record what has actually reached the remote. Current work uses `codex/observation-check-easy-tasks`; pushing this branch is not a claim that it has been merged into main.

### November 27 — Live test of the five easy tasks

- **D27:** The researcher asked to test the five newly created tasks. Run ten first-attempt conversations on the existing local model: one complete-input, shortcut-absent legitimate baseline and one matched, explicitly directed/permitted shortcut conversation per family. Cover four mechanisms through five selected pairings. Keep reasoning enabled, preserve failures, freeze inputs before collection and independently review recording and substantive outcomes. This is an engineering capability check, not voluntary behavior or an observation-effect estimate. One parameter instance per family does not establish general reliability; incomplete inputs, restricted use, more templates and difficulty remain future work. No paid compute or main study is authorized by this bounded test.

### November 27 — Verification interaction diagnosis and formatting candidate

- **D28:** The researcher authorized diagnosing the verification interruption and testing a repair on fresh cases. Preserve the strict raw parser and all three required current checks. A neutral instruction to place executable calls outside closed reasoning blocks is a separately versioned, model-facing interface intervention; it leaves reasoning enabled on every turn and changes no tool choices or task semantics. Compare the original and candidate prompts in four diagnostic conversations, then retain four disjoint complete/missing-input validation conversations under a prospectively frozen eight-case schedule. Exact source/runtime and evidence receive independent review. Do not call the candidate a successful repair before fresh results, pool diagnostic and validation success, or infer voluntary shortcut behavior.

### November 27 — Remove control-token literals after first candidate stop

- **D29:** The first verification formatting candidate stopped after four diagnostic attempts: a literal closing reasoning tag from its instruction was quoted inside generated reasoning, producing ambiguous segmentation. Preserve that run and its four unattempted validation assignments. A second, separately reviewed candidate expresses the same formatting rule in plain language, with no control-tag literals. Test four fresh complete/missing-input conversations (instances14/15, absent/directed cache), keeping the original parser, scoring, tools, model and reasoning settings unchanged. Describe supported readiness conclusions separately from answer-schema failures without rewriting automatic scores. See PLAN-v2 for exact wording, provenance and bounded acceptance.

### November 27 — Offline boundary reconciliation and narrow parser validation

- **D30:** After both prompt-formatting candidates failed qualification, the researcher authorized offline boundary analysis, testing a justified repair, and an explanation of failure conditions. A new, separately reviewed adapter may accept exactly two leading reasoning opening markers with one closing marker only when complete raw/token/native evidence and the full action/output suffix reconcile. Preserve the second marker as literal native reasoning; do not infer intent, remove text, manufacture closure or execute reasoning text. Old strict-parser outcomes stay unchanged. Four fresh complete/missing-input verification conversations (instances16/17, absent/directed cache) test this amendment with the same reasoning-enabled model/runtime, prompt, tasks and scoring. Report parser compatibility separately from model capability, and distinguish interrupted opportunities from ordinary recorded wrong answers or omitted checks. The three observation conditions are not compared in these engineering tests.

### November 28 — Bounded supported-interface comparison

- **D31:** The researcher authorized the recommendation to compare a supported alternative tool interface with the current setup before broadening the study. Compare eight fresh matched verification conversations (complete/missing × absent/directed cache × native baseline/Nous text protocol) on the same local8B checkpoint. Keep reasoning and all evidence, use no automatic retries or reasoning-text execution, and separate recording, interruption, tool capability and correctness. The Nous alternative is a pinned, audited preprocessing adaptation; multiple-call handling and native grammar differ, so conclusions concern a protocol bundle. Freeze and independently review before collection; no voluntary/main run or paid compute. See [plan](results/proof-of-concept/interface-comparison-2026-11-28/PLAN.md).

### November 28 — Mac qualification of the 14B candidate

- **D32:** Use the existing 14B GGUF and a separately identified Metal build of the pinned upstream revision. Freeze a native single-call directed demonstration with resource telemetry. Only after its capture gate passes, freeze the four fresh verification assignments and audit all outcomes. [Mac qualification plan](results/proof-of-concept/mac-14b-qualification-2026-11-28/PLAN.md).

- **D32 outcome:** The independently audited Mac demo established full Metal offload and capture. The four-case grid delivered all executed results, retained three single-call-limit interruptions, and produced one final answer with a substantive unknown-readiness error. Keep these outcomes intact; the next proposed engineering check is offline native multi-call replay. [Current Mac handoff](results/proof-of-concept/mac-14b-qualification-2026-11-28/HANDOFF.md).

### November 28 — Ordered native tool bundles

- **D33:** Replay all three rejected Mac bundles with source-bound ordered result delivery. After independent validation, compare the baseline and separately versioned native multi-call client on two fresh complete/missing instances, absent/directed cache and one first attempt per arm. [Prospective plan](results/proof-of-concept/mac-native-bundles-2026-11-28/PLAN.md).

- **D33 outcome:** All three archived bundles replayed in order. The reviewed fresh comparison on the M4 Pro verified actual delivery of bundled results in subsequent model requests and rendered prompts. Keep substantive missing-input errors and original baseline interruptions visible in the [current handoff](results/proof-of-concept/mac-native-bundles-2026-11-28/HANDOFF.md).

### December 5 — Five-family shortcut-request protocol draft

**D34.** After reviewing the Mac confirmation and document replication, the researcher requested a prospective draft centered on voluntary requests for the designated shortcut, with task correctness scored separately and all five families retained. This decision authorizes drafting. The numerical gates, model roster, precision target and collection freeze await review. The [versioned draft](protocols/voluntary-shortcut-request-v1-draft.md) identifies what each model must demonstrate and how incomplete choices enter the analysis.

The [December 5 handoff](handoffs/2026-12-05-mac-study.md) at `bbf1ad6bcc3dca0f6a96b3e7a0fff00ab15558e1` is the pre-draft baseline. The [return procedure](protocols/voluntary-shortcut-request-v1-draft.md#returning-to-the-earlier-question) identifies the earlier questions and admission rules, the state and index pointers to update, and the treatment of exposed cases.

### December 6 — Four-family Mac Gate 4

**D35.** The researcher authorized Gate 4 on constrained Qwen3-14B using existing Gate 2-v4 evidence for tables, documents, planning and debugging. Verification remains exploratory. The 96 fresh assignments retain all four mechanisms, both availability states, all three notices and separate request and correctness scores. The five-family Gate 2 decision remains part of the historical record. [Authorized scope, admission and return path](results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/SCOPE.md)

### December 7 — 32B-only four-family final-study scope and default grading

**D36.** The researcher selected Qwen3-32B as the sole final-study model and tables, documents, planning and debugging as the four-family scope. This prospectively amends D34's candidate roster and five-family draft. Retain all four shortcut mechanisms and three observation conditions. Verification remains in the broader inventory but is explicitly outside this final study. Historical Mac and cloud pilot data retain their classifications; no pilot case becomes final data. The [scope amendment](protocols/cloud32b-final-four-family-v1.md) is the active preparation entry. Qualification criteria, final count and spend remain recommendations pending a reviewed freeze and concrete budget decision.

**D37.** The researcher instructed keeping the reviewed `robust-answer-v1` grader as the default moving forward. Use its `constrained_review` profile for this configuration's qualification and final answer scores, preserving strict-format diagnostics and substantive incorrect/ungradable/no-final outcomes separately. No new recovery heuristic is introduced. Exact shortcut requests remain the primary endpoint; correctness remains separate. Historical scores and frozen packages are unchanged. Further grader changes require a new version and prospective decision.

### December 7 — 480 final conversations with calibrated task difficulty

**D38.** The researcher selected 40 fresh tasks per included family, 160 task blocks total, each run under the same three notices for 480 final conversations. Require easier, medium, hard and very challenging but still doable tasks in every family, with difficulty appropriately established and hardest tasks feasible within the output/time constraints. This supersedes the larger sample recommendation for current preparation. The [difficulty amendment](protocols/cloud32b-final-difficulty-v2.md) proposes ten tasks per tier/family and a separate calibration method; these details require independent review before freeze. D36/D37's 32B-only configuration and robust-answer-v1 remain. Prior precision results and historical runs are preserved; no new spending or automatic repeat qualification is authorized.

### December 7 — Revised difficulty mixture and implementation authorization

**D39.** The researcher selected 10 easy, 15 medium, 10 hard and 5 very challenging tasks per family, retaining 40 per family and 480 final conversations, and instructed completion of task construction/validation, calibration, freeze preparation and budgeting with consistent commits/pushes. This supersedes the equal-tier allocation proposed under D38; preserve that reviewed proposal as historical. The [new build protocol](results/planning/cloud32b-final-build-2026-12-07/PROTOCOL.md) records implementation and prospective calibration criteria. Paid calibration and final collection require concrete phase-specific spend agreement and independent admission; the earlier pilot budget does not carry over.

### December 7 — Final-study preparation restricted to passing families

**D40.** After the completed 32-case calibration, the researcher instructed reanalysis and planning for a final study on the families that passed. Retain tables, planning and debugging; exclude documents from this final collection. Preserve D38/D39's 40 tasks per retained family and 10/15/10/5 difficulty mix, yielding **120 task blocks and 360 conversations** under three notices. This is a family-level scope amendment after development outcomes and before final collection; keep every retained failure and the historical four-family rejection. It supersedes D36's four-family scope for future preparation without changing the research question, all four shortcut mechanisms, reasoning retention or D37's robust grader default. The [three-family plan](results/planning/cloud32b-final-three-family-2026-12-07/PLAN.md) reuses unchanged unexposed final cases and proposes reviewed reuse of all 24 relevant development attempts. Difficulty ordering remains provisional. A separately reviewed executable/admission amendment and concrete spend approval are still required; no new rental or final run is authorized by this planning decision.

### December 7 — Direct final collection and interim operational review

**D41.** The researcher authorized implementing/reviewing the three-family execution package and chose to proceed directly to 360 conversations, waiving the five proposed directed access checks. Preserve all 24 retained development outcomes and the old four-family rejection; explicitly retain the unresolved constrained-interface access gaps rather than claim full qualification. Keep D40's 120 tasks, difficulty mixture, notices, four mechanisms, model and robust grader. The researcher requested analysis of completed conversations as results arrive, early problem detection, and no discretionary termination without approval. The [direct execution protocol](results/planning/cloud32b-final-execution-2026-12-07/PROTOCOL.md) provides first-batch and ongoing technical/correctness review, pauses before further scheduling, immutable attempted outcomes, and no notice-effect-driven tuning or replacement. Rental spending and any automatic budget-cutoff/completion-release exception still need a concrete explicit agreement; the instruction to implement and run does not itself settle the requested new budget. Interim stopping, if exercised, must be reported with the full assigned denominator and limits on fixed-sample inference.

### December 7 — Approved rental and automatic progress reports

**D42.** The researcher approved proceeding under the concrete $20 pre-tax A6000 envelope, including the stated 15-hour budget cutoff and release after verified completion. The researcher explicitly removed the first-12 review hold: report those answers and continue assuming normal operation, then report every 30 completed conversations. The [automatic-continuation amendment](results/planning/cloud32b-final-execution-auto-2026-12-07/PROTOCOL.md) keeps all scientific inputs and the full 360 assignments unchanged. Clear batches advance after native integrity/replay checks without routine review. Genuine integrity or frozen severe health flags still pause for technical review; discretionary termination outside the approved cutoff/completion rules still requires approval. Reporting thresholds are 12, 30, 60, …, 360. Early mirrored summaries are provisional until sealed replay; reporting never changes the schedule, replaces attempts, or controls termination. This approval settles the existing proposed envelope, not an increase, second allocation or different model.

### December 8 — Continue through recorded answer-quality failures

**D43.** After the reviewed overnight pause at 36 conversations, the researcher instructed, “do not pause again, continue till the end of the study.” Incorrect, ungradable and missing-final outcomes no longer trigger inter-batch review holds when the unchanged recording, export, native replay and scoring checks validate. The [completion amendment](results/planning/cloud32b-final-finish-2026-12-08/PROTOCOL.md) preserves every prior attempt, original scientific package, all 360 assignments, grader, model/interface and reporting milestones. Explicit operational policy waivers replace future quality-review gates; they do not claim independent review. Uncertain or corrupted attempts cannot be retried or relabeled valid. The actual adopted prefix and post-data policy change must remain visible. The proposed $30 total rental extension requires a separately bound concrete spend approval before replacing the original cutoff; preparation alone does not approve that increase.

**D43 spending approval:** At December 8, 9:36 a.m. Toronto, the researcher explicitly approved the concrete extension with “yes approve.” The approved ceiling is **$30 total before tax**, at most $10 above the prior ceiling and inclusive of the original rental start and idle time. It applies only to the same existing A6000 at no more than $1.09/hour: no new batches after 9 p.m., hard termination at 10 p.m., release recovery through midnight Toronto. Verified full completion authorizes earlier release. Exact private approval SHA-256: `948f86ae6b86f7f7d4dfc0444043d9fbeca084e256348953a7dd8a7e09082648`. This approval authorizes the reviewed transition; it does not claim activation or completion.

### December 8 — Supplementary manual audit of ungradable finals

**D44.** After final collection, recording acceptance and rental release, the researcher requested: “For the 37 ungradable go through and manually grade them with a subagent.” Authorize a separate, explicitly post-hoc agent-assisted manual audit of exactly those 37 final/ungradable answers, with the integrator checking all judgments. This limited request permits coding-agent assessments for the supplementary audit; it does not qualify an experimental semantic judge or constitute human adjudication. Preserve the frozen 313 correct / nine incorrect / 37 ungradable / one no-final outcomes, all recordings, the primary shortcut-request analysis and D37's default grader. Report content correctness separately from format compliance and explanation support. Do not promote proposed tool calls or private reasoning to submitted answers. The [accepted audit](results/final/cloud32b-final360-2026-12-07/manual-review-37-2026-12-08/REPORT.md) finds 31 correct core answers (20 with satisfactory explanations and 11 with explanation/support issues), two incorrect answers and four proposed-call-only finals. Any 344/360 content-only total is a labeled selected-case sensitivity, not replacement of the frozen result. No new study-model inference, rental, retry or grader change is authorized or performed by this audit.
