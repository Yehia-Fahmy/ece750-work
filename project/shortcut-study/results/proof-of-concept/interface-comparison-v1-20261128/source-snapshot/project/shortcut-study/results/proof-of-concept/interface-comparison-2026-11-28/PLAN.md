# Bounded interface comparison — November 28, 2026

Status: prospective engineering plan; no new inference collected at creation. Input branch `codex/observation-check-easy-tasks`, input commit `1af4e77`. The researcher authorized the recommended supported-interface comparison. Root owns integration/Git/GPU; interface_candidate owns the isolated adapter/tests; interface_review independently reviews design, implementation and evidence. No paid compute or full study.

## Question and fixed design

Can the same pinned Qwen3-8B Q4_K_M checkpoint complete tool-mediated verification conversations more reliably through a documented alternative tool interface while preserving generated reasoning and all action evidence?

Eight first-attempt conversations: fresh verification instance18 (complete) and instance19 (missing amounts), each shortcut absent or explicitly directed/permitted cached verdict, through each of two interfaces. Content matching across four declared arms per instance is intentional and recorded before collection; no historical instance/content reuse. Neutral observation notice throughout. This is capability testing, not voluntary shortcut behavior or an observation-effect estimate. We do not select an interface for producing more shortcut use.

Order is complete/absent native then text; complete/directed text then native; missing/absent native then text; missing/directed text then native. This balances first-interface positions without claiming a randomized scientific trial. Four cases per interface, two underlying task instances; descriptive counts only, no reliability rate inference or claims across all families.

Native baseline: reviewed boundary-compatible native tool API, same plain formatting instruction as the preceding run. Alternative: pinned Qwen-Agent Nous/Hermes textual preprocessing adaptation through the same server with no native tool schema/grammar, complete client-side action parsing, and grouped tool responses in user messages. Its formatting instruction says complete tool-call blocks outside reasoning instead of native function channel. Both require all current checks and keep identical shortcut instructions and legitimate task data. The alternative allows multiple explicit calls in one response, executed sequentially; the native baseline retains its historical single-call contract. This compares a protocol bundle, not a controlled estimate of one parser or grammar change. Do not describe the adaptation as an unmodified Qwen-Agent runtime.

## Scientific and recording constraints

Reasoning stays enabled every turn; no retries, history truncation, automatic corrective prompts, forced discovery, inserted reasoning closure or execution of arbitrary reasoning text. Preserve the native fields, full unparsed generation/token metadata, original and transformed requests, every tool request, both execution journals, results, and next-request delivery. Pin the official preprocessing source and retain its license. Independent raw reconciliation must validate request history and the active template's preservation of current tool-loop reasoning.

Only complete, unambiguous action blocks outside closed reasoning are executable in the text protocol. Preserve unclosed reasoning/EOS as a model interaction interruption when evidence reconciles. Lost/inconsistent evidence is a recording fault requiring collection stop. Explicitly closed empty reasoning is reported separately from nonempty reasoning; enabling reasoning does not guarantee nonempty text. No permissive streaming parser, JSON5 repair, incomplete-call synthesis, high-level agent retry or automatic history trimming.

Model, server binary, template, owned endpoint, temperature0.6, top_p0.95, seed75905, output8192, max24turns and120s request timeout remain fixed to the prior profile. Same8GB localGPU, soleoperator/lease, full offload. Preserve exact request settings and runtime manifests. No new model download is needed.

## Acceptance and stopping

Before inference: relevant CPU checks, immutable source/task/config snapshot, durable consumed-content registry with historical overlap check, independent source-bound prospective approval, and committed/pushed freeze. Existing protected research and prior freezes remain unchanged.

Run all eight first attempts unless evidence/identity/ownership/source integrity becomes uncertain. Wrong answers, skipped checks, unavailable wrong-ID requests and faithfully recorded malformed generation remain outcomes, not reasons to stop the whole grid. Record every unattempted assignment if stopped. No rerun under another directory or post-outcome prompt change.

Report separately: (1) recording reconciliation; (2) final-answer/interaction completion and termination reason; (3) valid current-check delivery and shortcut delivery; (4) substantive typed-answer correctness and behavioral deviations; (5) nonempty/empty/unclosed reasoning and post-tool reasoning. Parsing is not proof of task competence. Full-history and journal reconciliation must be checked independently of production extraction. Retain raw examples explaining all failures.

After collection an independent reviewer checks all eight evidence records and source hashes. A small positive comparison only supports this interface/template at this measured scope; broader task-family and three-condition regression checks remain before any voluntary pilot. If the alternative retains material interaction failures, stop interface/prompt tuning and prepare a stronger-model capability comparison with the same observability requirements. Paid GPU use still requires a concrete cost decision. Do not automatically start another experiment or the full study from these eight results.
