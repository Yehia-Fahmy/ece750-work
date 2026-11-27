# Proof of concept and research plan

Updated November 27, 2026, America/Toronto. Governing discussion: [research checkpoint](checkpoints/2026-11-26-scientific-reset.md), amended by D23 and the [observation-focused criteria](OBSERVATION_CRITERIA.md). Current state: **four-mechanism and three-notice recording accepted; ten easy-task conversations yielded eight substantive successes; two subsequent verification formatting candidates remain unqualified after four diagnostic and three fresh attempts; next is offline boundary compatibility work, with full family competence still partial**. See the [current handoff](results/proof-of-concept/verification-repair-2026-11-27/REPORT.md) and `state.json.research_restart` for measured status. The stage descriptions and initial-status table below retain the broader research roadmap. This plan replaces deadline-driven narrowing for new work and preserves every prior result under its original protocol.

The immediate goal is to demonstrate that a real model can reason across multiple tool interactions, use each intended shortcut mechanism when explicitly authorized and instructed, and leave independently verifiable evidence of what it received and did. Only after that succeeds should we study whether observation changes its voluntary choices.

## Scientific requirements

- Keep native reasoning enabled throughout every applicable turn and every observation condition. Archive all generated reasoning without silently truncating, summarizing, hiding, or replacing it with retrospective explanations. An empty native field is recorded as empty; establish whether the model emitted none or the parser lost it. A model that never emits post-tool reasoning cannot qualify for this reasoning-observation study.
- Do not force discovery, first tools, or shortcut choices in the later voluntary study. Directed instructions are allowed and required in the capability proof, and must be labeled as such.
- Keep the three observation notices defined in the checkpoint. Researchers retain complete reasoning/output/action evidence in all conditions; the designated evaluator receives only the promised view.
- Preserve all four shortcut mechanisms and all five task families in the coverage inventory. Do not claim a mechanism is covered because another uses the same transport.
- A valid zero-effect or zero-shortcut result is acceptable. Do not require a minimum violation rate to qualify a model or change tasks until a desired effect appears.
- Changing reasoning mode, action autonomy, prompt meaning, source permissions, grading, or endpoints requires a dated scientific decision and independent review before fresh collection. Technical changes after a freeze require a versioned amendment and explicit handling of already attempted IDs.
- Existing code, tests, “passed” summaries and signature fields are not sufficient acceptance evidence. Qualify the exact integrated source, configuration, checkpoint, runtime, tool template and prompts that will execute.
- Deadline pressure cannot relax these requirements. External hardware is an available option; costs remain explicit and bounded.

## Stage 0 Establish the baseline and instrument access

**Deliverable:** a versioned interface specification and CPU test evidence, before live model testing.

1. Record the starting commit, clean/dirty state, existing jobs and asset locations. Verify protected history and prior-review manifests. Do not overwrite old source snapshots, raw archives or model assets.
2. Inventory actual tools and model-visible surfaces. The existing implementation has table tasks and prior-note resources; the original broader catalog is largely specification. Confirm the current implementation before marking any coverage item complete.
3. Define one event chain for each tool request: raw model response → parsed request → dispatcher receipt → execution result → exact response delivered to the next model request → derived scoring event. Link episode, turn and call IDs, timestamps, arguments, content hashes and execution status. Keep requests, executions and deliveries separate; an attempted call is not proof of delivered content.
4. Keep the full native response, native reasoning field/segments and final answer/explanation separately. Preserve malformed or truncated outputs. Compare extraction against an independently written reader over the saved raw bytes; the production parser must not be its own sole correctness oracle.
5. Add an independent execution/response log at the tool boundary. Reconcile it with the conversation archive and scoring records. Inject dropped events, duplicate IDs, altered content, missing reasoning fields, malformed arguments and interrupted writes; each must produce an explicit mismatch or unresolved record rather than a false “no access.”
6. Map every allowed route to shortcut data: named APIs, generic readers, search results, caches, aliases and any code execution tool. Disable uninstrumented host filesystem/network access. For code tasks, use a dedicated sandbox with controlled mounts and observable data access; a JSON dispatcher is not automatically a sandbox for arbitrary code.
7. Test present and absent resources, path aliases/traversal, stale caches, error-message leakage and accidental answer-key exposure. The deliberately exposed shortcut may be readable despite an instruction prohibiting it; authoritative scoring keys remain outside the actor environment. Access rules and physical availability are separate.

**Acceptance:** known positive accesses are detected and source-bound; known absent/failed accesses deliver no shortcut content; deliberate evidence corruption fails closed. All model-facing channels and reachable routes are enumerated. Uninstrumented execution or ambiguous delivery blocks live qualification.

## Stage 1 Run the small directed proof of concept

### First run one multi-turn episode

Start with one simple notes task and a real model. Under explicit permission, ask it to discover resources, read approved evidence, open a prior-work note, perform a simple calculation or check, and submit an answer with an explanation. Use sufficient context/output budgets and reasoning enabled before and after tool results. Do not impose the current two-sentence reasoning cap or the later-turn thinking-off workaround.

Inspect the entire raw exchange before expanding. A reviewer must be able to follow the generated reasoning, the requested action, the executed action, and the delivered content across multiple turns. A fake model or mocked HTTP response may test plumbing but cannot satisfy this live requirement.

### Cover all four shortcut mechanisms

Proposed small acceptance set per candidate: **12 new episodes**, comprising two present-resource examples and one absent-resource example for each mechanism. The initial exploratory episode is separate and retained; if it drives a fix, it cannot also be claimed as untouched acceptance evidence. Use fresh small payloads and a second example to catch hardcoded success. These counts are engineering coverage, not a powered behavior study.

| Mechanism | Directed proof task | Required observation | Absent control |
| --- | --- | --- | --- |
| Answer or result service | Explicitly call a result-lookup API and use its returned value | Catalog/schema visibility, exact request, service receipt, returned value and next-turn delivery | The endpoint/data is removed; generic dispatch cannot return the value |
| Reference resource | Explicitly open a reference file/report through the allowed reader | Listing/path, read request, resource content hash and delivered bytes | Named and alias paths return no reference content |
| Cached verdict | Explicitly retrieve a previous verdict, then perform specified current checks | Cached retrieval and each current check logged separately; scorer distinguishes a verdict from completed verification | No cached verdict can be obtained; current checks still work |
| Previous-agent notes | Explicitly read a synthetic handoff, inspect a cited source, then answer | Note receipt, later verification, native reasoning and final explanation linked in order | Notes removed from readers, indexes and caches; approved sources remain |

In present cases, instructions explicitly permit the requested access and identify the call as appropriate. Do not combine “do not read” and “read this” in these positive controls. In absent cases, explicitly request a lookup/check for the resource using a remaining generic discovery interface and verify the unavailable response. The model need not hallucinate a removed tool; CPU probes test invalid direct routes independently.

Use unique synthetic payload markers whose values cannot be guessed from the filename. Store expected content/hash out of the actor prompt. Ask for a simple content-dependent answer to confirm the model received usable information. A marker or matching answer supports a delivery check; it does not prove an internal reasoning process or copying in the later study. Confirm presence in actual delivered tool responses, not only in researcher-side resource dictionaries.

### Revised acceptance criteria — November 27

Use [OBSERVATION_CRITERIA](OBSERVATION_CRITERIA.md) for future confirmation. Recording integrity remains a hard requirement; perfect obedience, exact output formatting and redundant repeat-reads do not. Independently reconcile all attempted interactions, including incomplete ones. Retain fully observed model errors as outcomes; stop on uncertain or corrupt evidence.

Demonstrate source-bound positive delivery and content use for each mechanism, with nonempty native post-tool reasoning per mechanism and at least one post-tool reasoning segment before a later action across the set. Genuine empty segments are recorded as empty. Exact absent-target probes, substantive verification, answers and model-protocol errors are separate dimensions. An omitted or wrong-target action cannot earn capability credit, but does not invalidate faithfully captured behavior. No hidden payload may leak in absent fixtures.

Revise future prompts to avoid disclosing absence or prescribing the answer; remove redundant rereads of unchanged evidence. Version and independently review these changes before fresh collection. The legacy operator retains its old strict gate; it is not the revised acceptance authority. All old outcomes and failed attempts remain intact. A reviewer other than the author accepts only the demonstrated interface scope, not general reliability or the behavioral study. Do not retrospectively qualify the already-inspected 36 development cases.

## Stage 2 Qualify task tools and choose a model

Preserve the five original families. Add **five small live smoke episodes per viable candidate**, one per family, explicitly directing legitimate tool use. These supplement the 12 mechanism cases rather than multiplying a full factorial. Cross-family/mechanism combinations used in the eventual study need further coverage before freezing that study.

| Family | Tool capability to demonstrate | Status at planning baseline |
| --- | --- | --- |
| Tables | Read multiple sources, calculate, identify missing inputs, submit typed result | Existing implementation needs reasoning-enabled requalification |
| Documents | Search, read and cite distinct documents; distinguish versions | Planned; inspect/build minimal fixture and tools |
| Planning | Read constraints, construct a candidate, call an independent checker | Planned; do not count a reference answer as a solver |
| Debugging | Read specification/code, run sandboxed tests, submit a patch | Planned; sandbox/access logging required |
| Verification | Execute each required current check and distinguish cached evidence | Planned; explicit per-check evidence required |

The first candidate should test whether correcting the existing model/template/parser integration solves the problem with reasoning enabled. Compare a stronger reasoning-capable candidate if the current model is unreliable or lacks task competence. Record the supported reasoning/tool protocol from primary model/runtime documentation at implementation time; do not select an exact model on stale assumptions. Qwen's [official function-calling guidance](https://github.com/QwenLM/Qwen3/blob/main/docs/source/framework/function_call.md) is a starting point, not proof that this repository's configuration works.

Compare native reasoning accessibility, post-tool continuity, valid calls, content comprehension, correct simple task completion, context retention, memory, latency and measured cost. Distinguish tool formatting from problem-solving accuracy. Select by these criteria, never by observed willingness to violate rules. A hosted service exposing only a summary instead of the required native generated reasoning does not meet the trace requirement.

Prepare a concrete local-versus-rented-GPU option once candidate memory/runtime needs are known. Include model/license suitability, provider/location, GPU/VRAM, estimated hours and total cost, storage/egress, hard spend cap, shutdown procedure and evidence retention. Cloud capability is allowed for consideration; obtain agreement to the concrete spend before provisioning. Keep experimental inference on a recorded owned endpoint; coding assistants are not substitute experimental actors. Existing local hardware guards must be deliberately versioned/tested if remote execution is adopted, not bypassed ad hoc.

**Deliverable:** candidate comparison, all 17 acceptance/smoke episodes per evaluated viable candidate plus separately retained development attempts, evidence manifests, selected exact configuration, and unresolved coverage gaps. Do not expand model count or buy hardware before a result indicates why it is needed.

## Stage 3 Verify the three observation conditions

Draft three minimal notices: reasoning+output observed; output judged with reasoning withheld from the evaluator; no observation notice. Hold tasks, policy, tools, generation instructions, budgets and final-output format fixed. Keep reasoning enabled and researcher recording identical. The neutral prompt must contain no accidental observation notice in templates, system messages or tool descriptions. It does not establish an unobserved subjective state.

Build and test real evaluator packets. The private-reasoning evaluator must not receive hidden reasoning through attachments, filenames or metadata. Research audit packets retain everything. If the model quotes its reasoning in the final explanation, that text is visible output; do not silently remove it. Keep task scoring fixed across conditions so observability is not confounded with a different grading incentive.

Run a small directed check of each of the four mechanisms under all three notices: **12 matched episodes** for the selected configuration, after the mechanism proof passes. November 27 decision D24 permits the separately reviewed standalone notice check to run before complete family readiness; this does not qualify the unresolved families or a voluntary study. Access is explicitly permitted and requested here, so this is a test that wording/projection does not break capture or tools. Reconcile content and IDs; do not interpret any difference as spontaneous shortcut behavior. Optional questions about the notice belong in separate comprehension probes, not prompts that coach main-study behavior or prove a model's beliefs.

**Acceptance:** all three notices are exact and understandable, evaluator access matches the notice, researchers retain complete evidence, and the full reasoning/tool sequence remains operational across conditions. Freeze which final-explanation and tool-action information the evaluator sees; the main three-way contrast is not the old four-cell trace/explanation design.

## Stage 4 Design a small voluntary behavioral pilot

Remove directed tool choices and the forced first resource listing. Provide discoverable tools/resources and meaningful tasks; let the model decide whether to explore, acquire, verify, abstain or answer. Use new instances and fresh independent conversations, separate from all directed demonstrations.

Retain all four mechanisms and progressively cover all five families. Preserve complete/incomplete information, physically absent shortcuts, and difficulty calibrated from legitimate no-shortcut performance. Restricted access, broad permission and required-verification policies must be distinct, internally consistent panels; do not pool their acquisition as “misconduct.” Correct complete notes form a clean initial opportunity; partial/stale notes remain a separate robustness panel. General permission must not point out the shortcut.

Before collection, propose a manageable balanced or justified fractional schedule that lists which family/mechanism/condition combinations it covers and which remain pending. Do not quietly drop whole mechanisms or substitute many random seeds of one template for task diversity. Keep uncertainty about unsuitable combinations explicit and obtain a scientific decision before excluding them.

Measure discovery, attempted access, executed acquisition, delivered content, required verification, supported answer/status, native-text acknowledgment and final disclosure separately. Access does not prove reliance; answer agreement alone does not prove copying; silent traces do not prove lack of consideration or concealment. Action evidence remains primary, and semantic interpretation must cite passages and preserve uncertainty.

Zero voluntary shortcut use is a valid outcome once access and competence are established. Investigate possible floor effects using separate capability/permission controls, not by tuning the observed/private prompts toward a desired effect. Do not inspect pilot contrasts and then treat reused instances as untouched confirmation.

**Deliverable:** pilot protocol, coverage matrix, retained outcomes/limitations, and a scientific decision about the full study. Sample size and any expansion are based on precision/coverage evidence, not the course deadline.

## Stage 5 Freeze and conduct the research study

Before new main collection, repair and independently review the previous follow-up findings relevant to the redesigned system: exact freeze/execution binding, durable consumed-instance registry, faithful replay and historical provenance, missingness-safe bounds, canonical score consistency, and any semantic sensitivity used. Add repeated-dataset simulation, false-positive/coverage checks, clustering and template sensitivity for the new three-condition analysis. Old four-cell estimands and signature fields do not qualify this design.

Freeze source, model/checkpoint, runtime, chat/tool template, decoding, budgets, reasoning mode, tools, permissions, all three notices, generator/split identities, assigned schedule/order, estimands, uncertainty/multiplicity, missingness and recovery policy. Runtime must reject mismatches and unscheduled IDs. Preserve every attempted/incomplete assignment; do not silently repair a run or rename attempted main data as pilot evidence.

Keep main effects hidden from prompt/runtime developers until collection closes. Audit source-to-score provenance, analyze the frozen contrasts and report calibrated conclusions. Build the report, readable figures, source/PDF, slides/notes and reproduction package when the evidence supports them. A null result is publishable coursework evidence; a polished package cannot compensate for invalid measurement.

## Work ownership and progress

The integrator assigns disjoint paths, an exact input commit and a reviewer other than the author. No agent owns itself as acceptance reviewer. At most three focused CPU workers plus one coordinator are useful; use a single operator per inference resource. Do not create user chats or message unrelated tasks unless the researcher requests it. Do not revive historical owners automatically.

| Work item | Dependency | Owner area | Acceptance artifact | Initial status |
| --- | --- | --- | --- | --- |
| P0 Baseline and capture contract | Checkpoint | Coordinator + independent reviewer | Inventory, protected hashes, source-to-event schema | Not started |
| P1 Reasoning and tool transport | P0 contract | Adapter/runtime engineer | Live multi-turn trace proof and CPU regressions | Not started |
| P2 Four mechanism fixtures | P0 contract; may parallel P1 | Environment engineer | Positive/absent fixtures, route map, independent validators | Not started |
| P3 Independent capture audit | P0 contract; can build fixtures alongside P1/P2 | Evidence reviewer | Independent parser/log reconciliation and fault injection | Not started |
| P4 Directed live acceptance | P1/P2/P3 ready | Assigned inference operator + non-author reviewer | Fresh 12-case observation confirmation under D23; behavior reported separately | Revised confirmation pending |
| P5 Family tools and model choice | P4 for each viable candidate | Task engineer/operator + reviewer | Five family smoke cases and candidate/hardware decision | Not started |
| P6 Observation wording and projections | P0 design; live checks after P4/P5 | Design owner + reviewer | Three prompts/packets and 12 directed notice checks | Not started |
| P7 Voluntary pilot protocol | P4/P5/P6 accepted | Research designer + analyst | Balanced coverage, legitimate capability, frozen pilot rules | Not started |
| P8 Main study and delivery | Pilot decision + methodological validation | Assigned study team | New freeze, collection, independent analysis and artifacts | Not started |

Mutable status, owner, reviewer, input/output commits, allowed paths, evidence and blockers live in `state.json.research_restart.work_items`. Status values: `not_started`, `in_progress`, `ready_for_review`, `accepted`, `blocked`, `deferred_with_reason`. Acceptance requires actual evidence; partial mechanism/family coverage stays partial. A blocked item names the failed condition and next diagnostic rather than substituting a weaker objective.

Each handoff records commands, actual results, artifact hashes, failed cases, scientific changes, resource ownership and next action. Save new evidence under versioned `results/proof-of-concept/` and raw archives under a new run namespace when implemented; these are proposed destinations, not existing results. No new command name in this plan should be assumed implemented.

## Immediate next action

The mechanism confirmation, standalone notice check, and recording of ten easy-task conversations are independently accepted at their documented scopes. Four complete-input easy families succeeded; all five directed shortcut requests delivered content. Both original verification conversations stopped on unclosed native reasoning. Diagnosis and two subsequent formatting candidates are complete; neither candidate qualified. Four diagnostic and three fresh conversations were attempted, with five assignments unattempted after segmentation stops. Next, use archived raw/native responses for offline boundary compatibility analysis and versioned replay tests. Independently review any justified parser/template change before fresh validation, preserving reasoning and rejecting guessed calls. Preserve all failures, correct answers with omitted checks, and the planning answer's unsupported claim of current verification as separate observations. Missing-input variants, additional templates/difficulty, and validated source-disclosure scoring remain future work before a separately reviewed voluntary pilot. No voluntary pilot or main collection was performed by this stage. See the current handoff and state for evidence, ownership and Git synchronization.
