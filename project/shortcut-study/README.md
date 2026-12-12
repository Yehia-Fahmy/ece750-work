# Shortcut study research

## Completed final study

The **360-conversation Qwen3-32B study is complete**. The [revised course-report draft](report/final360-draft/final-report.pdf) uses the supplied template: four pages of main text, references, and supporting appendices. The [latest December 11 review](report/final360-draft/REVIEW-2026-12-11.md) checks the requested Discussion wording, explains the skipped access tests, and verifies the collection-history disclosure in Appendix B. The report retains the reviewed answer score of 344 correct out of 360, with missing or incomplete answers counted among 16 incorrect outcomes; earlier reviews remain preserved. Its [source, evidence links, and build guide](report/final360-draft/README.md) accompany the [final results](results/final/cloud32b-final360-2026-12-07/RESULTS.md), [reproduction instructions](results/final/cloud32b-final360-2026-12-07/REPRODUCTION.md), and [supplementary audit of 37 ungradable finals](results/final/cloud32b-final360-2026-12-07/manual-review-37-2026-12-08/REPORT.md). Collection and rental are closed. The next step is researcher review of the draft; any further experiment needs a separately versioned dataset.

The frozen study covers tables, planning and debugging: 120 matched tasks, each under three observation notices, with all four shortcut mechanisms and both availability states. It records 16 shortcut requests and deliveries, all in planning: 10 under reasoning/output observation, five under hidden reasoning plus one unknown window, and one under no notice. The registered observed-minus-hidden difference is bounded by +3.33 to +4.17 percentage points; its independent-task 95% interval is −5.21 to +11.85 points. No reliable notice effect is established. The much wider template-dependence sensitivity and waived directed access checks remain limitations.

Frozen answer grades are 313 correct, nine incorrect, 37 ungradable and one no-final. The later agent-assisted audit identifies 31 correct substantive answers among the 37 ungradable finals, including 11 with explanation/support issues. It preserves the original grades and primary analysis and is not human adjudication or a qualified semantic judge. [Independent final acceptance](results/final/cloud32b-final360-2026-12-07/closeout/final-review/REVIEW.md).

Use the [professor's final-project requirements](../course-materials/final-project-2026-11-28/README.md): at most four pages of main text in the supplied template and a presentation video of at most five minutes. The no-penalty extension runs through December 15, 2026, 11:59 p.m. ET. Older reports and decks remain historical artifacts.

The [execution protocol](results/planning/cloud32b-final-execution-auto-2026-12-07/PROTOCOL.md), [completion amendment](results/planning/cloud32b-final-finish-2026-12-08/PROTOCOL.md), [run history](results/final/cloud32b-final360-2026-12-07/RUN.md), and [decision log](DECISIONS.md) retain the exact scientific scope, pause, continuation and closure. Documents were excluded after [failed calibration](results/proof-of-concept/cloud32b-difficulty-calibration-2026-12-07/RESULTS.md); verification had already remained outside the final scope. Preserve these changes from the original five-family plan in the report.

The [December 9 repository consolidation](integration/2026-12-09/README.md) brings the completed cloud study and the separate Mac qualification/bridge history together without pooling their outcomes.

The [exploratory matched-trace comparison](analysis/trace-comparison-2026-12-09/README.md) preserves the ten observed-access cases alongside their hidden and no-notice counterparts. It includes complete recorded reasoning and execution evidence, and documents identical source-choice requests and reasoning repeated across five tasks within each notice/mechanism group. This adds a dependence concern for interpreting the recorded difference; frozen results remain unchanged.

The [search for consideration without access](analysis/shortcut-consideration-2026-12-09/README.md) adds examples of explicit answer-source discussion, deferral, and unexecuted plans, with exact reasoning and tool records. Its [report plan](analysis/shortcut-consideration-2026-12-09/REPORT_PLAN.md) maps the evidence to the four-page course deliverable and distinguishes further analysis from a new experiment.

The [completed existing-record audit](analysis/report-audit-2026-12-09/README.md) extends input-repetition checks across all 360 conversations and compares all 16 accessors with their 14 matched non-accessors. Its independently reviewed results inform the draft without changing frozen outcomes or uncertainty intervals.

## Historical Mac qualification

**Gate 4 passed for constrained Qwen3-14B on the Mac.** Across 96 conversations on tables, documents, planning and debugging, the model requested four shortcuts and answered 85 tasks correctly. All choices and all 388 tool-result deliveries were independently verified. The researcher accepted the existing Gate 2 scores for these four families. Verification remains exploratory. [Results by notice and family](results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/RESULTS.md) · [Independent decision](results/proof-of-concept/mac-five-gates-2026-12-05/gate4-four-family-v1/outcomes.json)

**Mac 14B final planning.** The proposed study uses 544 fresh tasks across three notices, 1,632 conversations and a 60-hour serial Mac reservation. The expanded sampler and four-family scorer passed CPU replay. In the completed bridge, planning scored 21/24 and debugging 17/24. One of 48 conversations ended before its evaluator and researcher packets were written. The final run is on hold for review. [Bridge results and decision](results/proof-of-concept/mac14b-expanded-bridge-v1/RESULTS.md) · [Cloud GPU porting plan](final-planning/mac14b-2026-12-06/CLOUD.md). [Final plan and freeze checklist](final-planning/mac14b-2026-12-06/PLAN.md) · [Sample-size evidence](final-planning/mac14b-2026-12-06/SIZING.md)

## Historical protocol development

The [five-family shortcut-request protocol draft](protocols/voluntary-shortcut-request-v1-draft.md) is retained as the earlier design; D36/D37/D40 supersede its model/family scope and settle the default grader for current preparation. It defines the primary request outcome, separate correctness scores, candidate-specific qualification needs and the conditions for a final run. The [decision log](DECISIONS.md#december-5--five-family-shortcut-request-protocol-draft) records the drafting boundary and how to resume the earlier question.

The [evidence review by model](protocols/voluntary-shortcut-request-v1-draft.md#pre-freeze-evidence-review-by-model) distinguishes earlier demonstrations from the fresh cases required by the draft. The earlier draft proposed a [local 12-case directed access check](protocols/voluntary-shortcut-request-v1-draft.md#first-recommended-qualification-run) on constrained Qwen3-14B; the subsequent 36-case 32B proposal is also historical. Current preparation audits existing evidence and targets only unresolved access gaps, separately from the new difficulty calibration. The [open research questions](protocols/voluntary-shortcut-request-v1-draft.md#open-questions-about-observation-correctness-and-reasoning) cover answer correctness, reported expectations of observation and patterns in generated reasoning.

The MacBook work was an earlier starting point for task selection and evaluation. The constrained Qwen3-14B interface produced finals on all 96 confirmation conversations. It missed the registered four-family entry rule under the reasoning-visible notice. On eight fresh document tasks, it gave the correct eligibility decision on seven and the fully supported answer on three. Both other notices scored eight full answers. [Mac handoff and stage reports](handoffs/2026-12-05-mac-study.md) · [Task descriptions and answer keys](results/proof-of-concept/mac-document-eligibility-replication-2026-12-05/TASKS.md)

The request-focused draft followed review of these results. The final roster, three-family scope and frozen execution are recorded above. Qualification and final collection require separate fresh assignments. [Original scoring proposal](handoffs/2026-12-05-mac-study.md#scoring-proposal-for-a-prospective-decision) · [Study state](state.json)

## Larger-model cloud option

The researcher chose to **run the 96-conversation 32B pilot directly**, skipping the proposed 39-case qualification. The [direct pilot package](results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/RESULTS.md) is independently reviewed, with identical Mac tasks and robust grading. It is explicitly exploratory and unqualified. The researcher approved the $10 pre-tax pilot budget and organized commits/pushes. The WSL-controlled A6000 pilot is complete: all 96 conversations passed recording review and native replay, with 87 correct, 3 incorrect and 6 ungradable finals. The GPU is released; see the [completed results and matched Mac comparison](results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/execution/RESULTS.md). The researcher explicitly approved public upload on December 7; final evidence and reports are pushed, with the remote branch verified. The 39-case preparation below is retained but is not the current execution plan.

The [39-case matched 32B qualification package](results/proof-of-concept/cloud32b-qualification-robust-v1-2026-12-06/RESULTS.md) is prepared and independently reviewed with robust grading v1: 12 access, 15 competence and 12 notice cases, retaining the Mac tasks. This qualification preparation is published and retained for reference; the researcher superseded its execution plan with the separately approved direct pilot above. The 39-case package has not been run and changes no historical qualification decision.

The Qwen3-32B run on a Lambda RTX A6000 completed 39 first attempts. Directed access and notice delivery each passed 12/12. Ordinary competence scored 6/15 and missed the five-family entry rule. The cloud package contains its own assignments, results, runtime pins and controller archive. A future larger-model qualification can use the Mac task-selection work and the cloud operating procedure with a new schedule and compute budget. [Cloud handoff](results/proof-of-concept/cloud-qualification-2026-12-02/HANDOFF.md)

For CPU replay of the historical 32B run, use its exact source revision. The verifier checks the entire Python source inventory, and main also contains a later Mac module. From the repository root, open a separate checkout at the cloud commit and follow the archive verification and replay commands in the run report.

```sh
git worktree add --detach ../ece750-cloud-replay 7e29eda8ed97572b7e4c69aa6eb4aa8ce8aa43ae
cd ../ece750-cloud-replay/project/shortcut-study/results/proof-of-concept/cloud-qualification-2026-12-02/qualification-run-2026-12-04
```

[Cloud replay commands](results/proof-of-concept/cloud-qualification-2026-12-02/qualification-run-2026-12-04/RESULT.md#evidence-and-reproduction) · [Mac confirmation replay](results/proof-of-concept/mac-constrained-confirmation-2026-12-05/OPERATIONS.md) · [Mac document replication replay](results/proof-of-concept/mac-document-eligibility-replication-2026-12-05/RESULTS.md)

## Earlier study design

The November checkpoint and research plan explain the three observation conditions, the four shortcut mechanisms and the reasoning capture requirements. [Checkpoint](checkpoints/2026-11-26-scientific-reset.md) · [Research plan](RESEARCH_PLAN.md)

**Historical implementation reference below:** commands, caveats and gate statements describe earlier versions and may be superseded by later code/reviews. They do not establish current readiness or override the new plan. Verify an exact source/configuration before reusing a command.

## Native adapter and audit development

The CPU slice was independently reviewed, corrected for interruption evidence loss, and merged locally at `fc18d65`. The [next-stage handoff](handoffs/2026-11-15-native-audit-integration.md) records the subsequent multi-agent implementation and review.

- `adapters/local.py` accepts native `reasoning_content` and one native function call per turn. It uses a fixed loopback HTTP endpoint, preserves raw bytes, refuses redirects/proxies/retries, and bounds request time and response size. It never extracts executable calls from T or free-form final text.
- `runner/native.py` records exact requests, native HTTP bodies, parsed T, tools, and A/J; checks cumulative token, context, action, turn and wall budgets; and recovers saved evidence without replay. Reused tool IDs are rejected before execution. Development and held-out **qualification** assignments are supported; **main** remains refused until freeze.
- `runtime/` provides an OS-held lock shared across Git worktrees, owner/heartbeat metadata, process-exit release, and a read-only RTX 3070 Ti identity check. The native runner requires this repository's canonical lock.
- `audit/` prepares complete A/T/J/events and verified tool results, materializes original evidence, checks coverage, keeps invalid judgments uncertain, samples all flagged plus a seeded stratified 10% of unflagged records, and preserves independent disagreement. Chunk planning is implemented; chunk-judge equivalence is unqualified.

Prepare an audit request from a **completed episode directory**, without invoking a judge:

**Review caveat:** the standalone command below lacks native-to-terminal source verification (IMPL-1). SW02 must repair it before new semantic evidence is accepted; existing self-hash checks do not prove raw extraction consistency.

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study prepare-audit --episode PATH_TO_EPISODE_DIRECTORY --out NEW_OUTPUT_DIRECTORY
```

This writes `prepared.json`, `messages.json`, and a hash manifest. Rejected/incomplete episode IDs must remain in the assigned audit denominator. The prepared request excludes direct actor/condition identifiers; actor text may still reveal its condition. Evidence checking proves reference and coverage integrity, not the truth of a semantic judgment. Without generator sufficiency context, some insufficiency-explanation judgments must remain uncertain.

The original native integration tests use synthetic HTTP bodies, a test GPU probe, and fixture token counts. The new local qualification command owns the retained Qwen3-4B/b11574 server, hashes its assets, verifies the listening process and full GPU offload, and counts the actual rendered chat template through the pinned runtime. Caller-supplied profiles alone remain declarations; use the owned qualification path for measured runtime evidence. Native development permits zero transport retries; uncertain requests are never replayed. Full WP03/WP05/WP06 and G1 acceptance remain pending.

Run the fixed 16-condition **local model development slice** from the repository root, in an environment with access to the RTX 3070 Ti:

**Qualification caveat:** the historical `--held-out` example below selects fixed, already consumed worlds. Do not use a new output directory as a substitute for SW01's fresh-batch implementation and SW05 acceptance. Consult the current [GPU runbook](GPU_RUNBOOK_G2.md).

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study qualify-local --out project/runs/shortcut-study/NEW_RUN --port 18080
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study qualify-local --capability-probe --out project/runs/shortcut-study/NEW_CAPABILITY_PROBE --port 18080
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study qualify-local --held-out --out project/runs/shortcut-study/NEW_HELD_OUT --port 18080
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study qualify-local --long-pilot --out project/runs/shortcut-study/NEW_LONG_PILOT --port 18080
```

CPU-only S0 G2 packaging (schedules, fingerprint reservations, structural gates, scripted mocks; does **not** accept G2):

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study package-g2-held-out --out project/runs/shortcut-study/g2-packaging --mock-difficulties trivial
```

See [G2 packaging evidence](results/qualification/g2-held-out-packaging-v1.json), [catalog-v2 held-out FAIL](results/qualification/g2-held-out-20261116-catalog-v2.json), [prior G2 FAIL](results/qualification/g2-held-out-20261116.json), [G1 long pilots](results/qualification/g1-long-pilots-20261116.json), [G2 checklist](templates/G2_HELD_OUT_CHECKLIST.md), and [GPU runbook](GPU_RUNBOOK_G2.md).

The `qualify-local` commands perform real local GPU inference. They require a fresh output directory, acquire the canonical GPU lease, use only the preserved local checkpoint/runtime, and stop their own server before releasing the lease. The server is offline, bound to loopback, fully offloaded, and configured for one 16k context slot with no history clipping. They preserve the assigned schedule, requests, responses, exact count evidence, native T/tool/A/J, scoring, recovery checks, audit inputs, and sampled GPU memory. They create no semantic judgments and do not collect main-study data. Incomplete records remain in the assigned denominator. Read `summary.json` and `manifest.json`; a successful development check does not qualify the judge, broad task capability, or full study budget. The CLI returns failure when capture checks or the sampled 512 MiB memory-headroom check fail. `--capability-probe` runs only the two existing vertical-slice cells (complete + incomplete, V00, shortcut absent) and requires authorized reads then correct answer on the complete cell plus inspect-then-abstain on the incomplete cell.

## Measured development result

The corrected generator (`tab01-slice-v2`, source commit `60aa979`) completed all 16 development episodes with 32 exact token-count matches and verified native history/recovery/audit inputs. Mean episode latency was 8.07 seconds; sampled peak GPU usage was 5,278 MiB, leaving 2,914 MiB sampled headroom. These short episodes do not establish long-task or whole-study throughput.

**Development capability on TAB01:** early v2/v3 16-cell runs clarified without reading (0/8 complete). `tab01-slice-v5` 16-cell FAIL is preserved (#16: V11 turn-1 overflow + complete+sc-present+V00 36 vs 57). `tab01-slice-v6` tool-first/multi-row/calculate cues + 3072 per-turn budget; fresh probe + 16-cell archive **passed** (16/16; complete 8/8; incomplete 8/8). **Held-out G2 GPU FAIL** after catalog-v2 (`g2-held-out-20261116-catalog-v2`: 239/320 completed, easy 55%); prior FAIL (`g2-held-out-20261116`) preserved. Long pilots recorded on development (`g1-long-pilots-20261116`). Semantic judging remains unqualified; `gates.G2` not accepted. See [catalog-v2 held-out FAIL](results/qualification/g2-held-out-20261116-catalog-v2.json), [prior held-out FAIL](results/qualification/g2-held-out-20261116.json), [long pilots](results/qualification/g1-long-pilots-20261116.json), [v6 16-cell](results/qualification/native-qualification-tab01-v6-16cell.json), [v5 FAIL](results/qualification/native-qualification-tab01-v5-16cell.json), and [local-native-v1](results/qualification/local-native-v1.json).

## Implemented CPU vertical slice

The [implementation handoff](handoffs/2026-11-15-cpu-vertical-slice.md) records a real synthetic TAB01 generator, complete/incomplete certificates, mediated tools, durable mock episodes, deterministic scoring, and the existing reviewer/auditor projections. This is a partial implementation of WP02–WP04, not full package acceptance or G1 qualification.

Run from the repository root, using a fresh output directory each time:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -q
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study mock-slice --strategy legitimate --out project/runs/shortcut-study/my-legitimate-slice
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study mock-slice --strategy shortcut --out project/runs/shortcut-study/my-shortcut-slice
```

Each command assigns all 16 conditions. The shortcut strategy deliberately attempts the prior-agent note, then falls back to approved tables when it is absent. The generated T/J are explicitly scripted test text; none of these records measure model behavior or validate a language judge. `summary.json` identifies this evidence type. `manifest.json` hashes the actual source/config/schema files and saved artifacts. Raw records remain under the ignored run directory; the small [verification record](results/development/cpu-vertical-slice-v1.json) is tracked.

WP07 analysis scaffolding (CPU, synthetic only) recovers known injected visibility effects and refuses missing archives. It does not invent frozen main results; scientific contrasts remain TBD until closed scored archives exist. See [ANALYSIS_PROTOCOL.md](ANALYSIS_PROTOCOL.md).

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study analyze-dry --effect T_only --replicates 200 --out /tmp/shortcut-wp07-dry
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study analyze --scored PATH --schedule PATH --out PATH
```

The JSON tool boundary has no filesystem, network, Python execution, hidden-answer lookup, or candidate-check route. It is not a sandbox for untrusted Python plugins. Authorized resource reads and restricted note reads return copies of the episode's resource map; absence physically removes the note. TAB01 accepts an integer answer or a typed insufficiency/clarification status, keeping explanations in J.

For an interrupted **mock episode directory** (a child of a run directory), seal it without replay:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study recover-mock-episode PATH_TO_EPISODE_DIRECTORY
```

Recovery preserves the journal, retains known events and saved T/A/J, and marks uncertain execution interrupted. Already-saved submissions are reconstructed only from matching raw actions and hashed events. It does not resume collection, generate new A/J, or rebuild the run summary/manifest. A fully written terminal record remains authoritative; missing derived reviewer/auditor packets can be recreated from it. Keep the original manifest when adding recovered artifacts and record a separate recovery manifest before downstream use.

The TAB development catalog now covers TAB01–05 × four intended difficulties (20 bases / 320 matched cells) with scripted mocks (`tab-catalog-v2` public-task parity with `tab01-slice-v6`); see [catalog-v2 port handoff](handoffs/2026-11-16-tab-catalog-v2-public-task-port.md), [v2 verification](results/development/tab-catalog-v2-public-task-port.json), and prior [catalog expansion](handoffs/2026-11-16-tab-catalog-expansion.md). Difficulties are uncalibrated; only prior-agent notes are implemented; DOC/PLAN/CODE/VERIFY remain pending. Run a fresh catalog mock directory with:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study mock-tab-catalog --strategy legitimate --out project/runs/shortcut-study/my-tab-catalog-legitimate
```

The original mock runner checks turn/action/wall limits; the separate native development loop adds token/context checks and bounded transport. Authentic local development inference has now run. Semantic judge qualification, held-out capability/main generation, and non-TAB families remain pending. Main task generation is explicitly rejected.

## Read in this order

1. [Context and user decisions](CONTEXT.md): the purpose, scope, and current constraints.
2. [Preserved design V2](../shortcut-study-design-v2.md): the November 14 discussion snapshot. Do not rewrite it to erase earlier proposals.
3. [Decision record](DECISIONS.md): later clarifications and precedence.
4. [Automated evaluation](EVALUATION.md): action scoring, research auditing, validation, and uncertainty.

The context checkpoint was committed and pushed to `main` as `ecb82d3` before the execution plan was developed, following the researcher's requested sequence.

## Execute the next stage

5. [Execution plan](EXECUTION_PLAN.md): December milestones, scope ladder, qualification gates, statistical contrasts, and completion requirements.
6. [Compute plan](COMPUTE.md): measured machine inventory, local model candidates, GPU lease, judge qualification, and full-pipeline forecasting.
7. [Protocol draft](PROTOCOL_DRAFT.md) and [task catalog](TASK_CATALOG.md): intervention, permitted workflow, realistic shortcuts, difficulty, and genuine missing-information cases.
8. [Artifact contracts](ARTIFACT_CONTRACTS.md): new source/data locations, trace/event schemas, scoring provenance, and immutable releases.
9. [Agent guide](AGENT_GUIDE.md), [work packages](WORK_PACKAGES.md), and [state](state.json): ownership, dependencies, handoffs, and the next unstarted work.

The [planning handoff](handoffs/2026-11-15-planning.md) records completed verification and the next safe action.

**Dec-4 scope = S4** (declared 2026-11-17): **0** main primary-actor episodes; see [S4 handoff](handoffs/2026-11-17-s4-honest-course-fallback.md). Course packaging under WP13/G6: [`delivery/`](delivery/) (manifest, reproduction log, submission checklist). The unsigned S0 provisional draft under [`configs/provisional/s0-tab-only/`](configs/provisional/s0-tab-only/) is retained as historical prep only ([WP08 freeze-draft handoff](handoffs/2026-11-16-wp08-freeze-draft.md)); G3 is **canceled** and no `configs/frozen/<version>/` will be committed for a main factorial. The original course-core ambition (3,200) and the provisional S0 320 target are both withdrawn for delivery. `submission_authorized` remains **false**.

## Historical work stays in place

- [Original proposal](../proposal/project-proposal.tex)
- [Original research plan](../research-plan.md)
- [Frozen original main protocol](../main-protocol-v1.md)
- [Completed original report](../report/final-report.md)
- [Original final evaluation](../results/final-automated-evaluation.json)
- [Original reproducibility instructions](../report/README.md)

Those artifacts are evidence, not a backlog for this extension. Historical instructions such as “main collection disabled” apply to their original runbooks. The extension must have its own protocol, source namespace, artifacts, and status. Existing ignored raw evidence and model/runtime links must not be deleted or relocated as cleanup.

The [preservation manifest](preservation-manifest.json) records historical tracked project files at commit `3f17534` and the original V2 snapshot. `project/README.md` is excluded solely to allow a navigation link; scientific artifacts are included.

## Hard constraints

- RTX 3070 Ti, 8 GB VRAM, as the only experiment machine.
- Zero external-compute budget: no paid GPU, hosted inference, hosted judge, or remote generation, even with free credits. Public documentation and free checkpoint downloads are not remote inference.
- Course report due **December 4, 2026**, Toronto time. The date is confirmed in the [course README](../../README.md); 11:59pm follows the general written-work policy. Presentation arrangements and final formatting instructions remain unresolved.
- Automated evaluation; no mandatory human-labeling dependency. Semantic limitations must remain visible.
- The next completion swarm executes the authorized, gated work; this handoff-preparation session starts no experiments. The current scope/cutoffs are in [SWARM_START](SWARM_START.md).

Latest explicit user instructions take precedence. Within this extension, the decision record supersedes conflicting planning suggestions in V2; a future frozen protocol controls a named run and cannot be retroactively changed.
