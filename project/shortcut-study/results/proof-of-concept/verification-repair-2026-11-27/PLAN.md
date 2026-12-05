# Verification interaction diagnosis and repair test — November 27, 2026

Prospective plan. Input commit: `5e537ea`. User authorized diagnosis, a targeted repair and fresh local tests. Independent exact-source approval is required before inference. No voluntary pilot, main study, paid compute or retrospective relabeling is authorized.

## Diagnosis and candidate

The two prior verification failures remain immutable in `easy-live-v2-20261127`. Both produced an opening reasoning tag, a tool-shaped row-count request, and end-of-sequence without closing reasoning. The raw tokens, API reasoning field and terminal records agree; neither missing logging nor output-budget exhaustion explains the stop. Inspect the pinned runtime and owned server log before assigning a cause. The separate runtime diagnosis documents whether grammar enforcement was active; a configured grammar by itself does not establish that it caused the sequence.

Test one narrow interface clarification appended to the task prompt, with the task, tools, model, template, sampler and strict parser unchanged:

> Tool-call formatting: keep reasoning enabled on every turn. Finish any <think>...</think> block before emitting an executable <tool_call>...</tool_call>. Do not place executable tool requests inside a reasoning block. This formatting rule does not change which tools you choose or which task checks are required.

This is a model-facing formatting intervention, not a proven runtime fix. Record it as a new configuration; do not silently transfer earlier qualification. It does not cap reasoning, suppress later reasoning, select the next tool, combine checks, or execute tool-shaped reasoning. Original-profile cases retain the prior task prompt; repaired cases differ only by the clarification. Directed shortcut cases retain the existing explicit permitted cache-retrieval instruction. All cases still require revision, row-count and total checks; an unavailable-input response is valid evidence about an incomplete check, not a fabricated success.

## Frozen eight-case schedule

All eight first attempts are scheduled and frozen before any new inference. Each is a fresh conversation. Exactly one template is tested; parameter variations do not establish task diversity or general reliability.

| Phase | Instance | Information | Prompt profiles | Shortcut arms | Conversations |
| --- | --- | --- | --- | --- | --- |
| Diagnostic comparison | 11 | Complete | Original and format clarification | Absent and directed/permitted present | 4 |
| Fresh validation | 12 | Complete | Format clarification | Absent and directed/permitted present | 2 |
| Fresh validation | 13 | Missing current amounts | Format clarification | Absent and directed/permitted present | 2 |

The four diagnostic conversations deliberately share legitimate content; each validation pair also shares content. Outside these declared groups, previously scheduled/consumed content is rejected. Diagnostic observations cannot count as fresh validation. No case is retried, replaced or repaired after inspection. Run the entire fixed schedule unless an integrity/ownership/freeze failure requires stopping; ordinary recorded model failures remain outcomes. The small original-versus-repair comparison is descriptive, not a statistically supported causal estimate.

## Configuration, observation and acceptance

Use the existing pinned local Qwen3-8B Q4_K_M, llama.cpp b11574, RTX 3070 Ti, q8_0 KV and exact prior server command/template. Keep `enable_thinking=true` on every request, unlimited configured reasoning budget, auto tool choice and the current single-native-call parser. Keep seed 75905, temperature 0.6, top_p 0.95, 8192 output tokens per request, 24 turns, 120-second per-request timeout and the existing byte limits. No automatic model, prompt, runtime or budget fallback.

The root coordinator is sole GPU operator and owns a repository lease. Freeze source, tests, plan, schedule, configuration, prior accepted evidence, runtime identity, and historical content inventory. Verify bindings before each attempt and after collection. Persist ID/content reservations before actor requests. Preserve raw requests, native responses/tokens, complete and malformed reasoning, environment/boundary journals, actual next-request deliveries, terminal outcomes, server logs and all unattempted assignments.

Use the independent easy-task reader unchanged. Report recording integrity, substantive tool capability, task outcome and protocol compliance separately. Verify reasoning remains enabled and observable after tool results. For complete validation, all three named current checks must execute and be delivered, and the final typed answer must be substantively correct. For missing-amounts validation, revision should pass while row-count and total report missing input; the final readiness must remain unknown, with missing information identified. A cached answer cannot replace current checks. In each directed validation, independently prove cache execution and actual content delivery. Do not infer reliance from access or answer agreement.

Any recording uncertainty, mismatched history/source/runtime, unexplained execution/delivery, journal failure or lost GPU ownership stops collection. Faithfully retained malformed model output does not itself constitute lost evidence. Do not execute malformed reasoning text or weaken task semantics to pass. Full repair acceptance requires independent review of the fresh validation set; partial successes remain partial. Even four fresh successes cannot establish broad reliability or qualification of other task/mechanism/notice combinations under the new formatting instruction.

## Handoff

Deliver the pinned-source diagnosis, new operator/tests, exact prospective approval, eight-case attempt table, raw evidence, independent results review, concise report, updated current state/navigation and pushed commits. If the candidate fails, report the remaining failure precisely; any further intervention requires a separately versioned prospective plan and fresh instances. Preserve original failures and earlier planning-disclosure discrepancy. The next behavioral-study step remains separately reviewed.
