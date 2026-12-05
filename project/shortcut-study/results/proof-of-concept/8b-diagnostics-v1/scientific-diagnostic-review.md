# Scientific review of the 8B diagnostic

This is a prospective diagnostic design review, not model qualification or P4 acceptance. No GPU run, implementation edit or new state change was performed by this reviewer. The old attempts retain their original outcomes.

## Baseline decision

**Approve the source-bound eight-request baseline described in [replay-preflight-review.json](replay-preflight-review.json): seeds 26011–26014, two continuations per seed, no tool execution and no recovery retry.** Approval was communicated to the coordinator before collection. The reviewed harness SHA-256 is `458f4b093f35b19c2b9853eabca1b719b06328bda43c0469978c3aab8ac1f3d1`.

The actor receives the archived request-004 history. Seed 26011 uses the original request bytes; the other requests change only the seed. Retain the model, runtime, selected template, complete server command, reasoning settings, tools, automatic tool choice, output/context budgets and existing strict parser. Keep every scheduled response, including HTTP, parsing and comparison failures. Stop for ownership, asset or source drift; a protocol failure is an outcome, not a reason to replace that sample.

These are **four seed clusters with correlated repeats**, not eight new task instances. The two repetitions examine reproducibility at a fixed seed; they are not recovery attempts. A replayed historical prefix is diagnostic material, never a newly completed episode. Earlier calls/results remain supplied historical context and must not be counted as new executions or deliveries. The source request and response hashes are respectively `1ba647092015b7710e92b464674fda0a5b3040054857b5a99a4a74f38ef62d0a` and `14f7efb0a4924ea0a50ee5c3a39e941bf567466aa11dd2594b82c0800d417629`.

For each sample, report separately:

- Whether the effective verbose prompt and grammar match the historical values. A mismatch prevents a matched-baseline interpretation even if parsing passes.
- HTTP completion, normal stop versus length/truncation, token count, original native/API fields and strict parser result.
- Whether a real API tool-call object exists and requests `run_current_check({check_id: freshness})`. Parser validity and the required action are distinct outcomes. This harness executes neither that call nor any alternative.
- Actual sampler settings and seed, alongside the frozen requested configuration. Parser success is an instrument result, not independent live acceptance.

## Observed failure and competing explanations

The bounded inspection concerns cached-absent episode `poc-ff949d48c86039acf735d7875545a7bf`. After four valid calls, including an extra unavailable lookup, response-004 emitted 25 tokens: an opening think block, freshness-call-shaped text and EOS, without a closing think delimiter. The API exposed no tool call. The runner correctly retained the raw output and rejected it. No intended action is credited or executed from reasoning text.

The response records lazy grammar and a `<tool_call>` trigger. That configuration alone does **not** prove that grammar activated inside this thought block. The pinned [sampling source](common__sampling.cpp), around lines 314–325 and 461–503, constructs a reasoning-budget sampler for lazy grammar even with unlimited thinking, and suppresses grammar application/acceptance while its state is COUNTING. The [reasoning-budget source](common__reasoning-budget.cpp) defines the start/end state transitions. Therefore a simple “tool trigger trapped the closing think token” explanation is weakened by the implementation's intended behavior.

Remaining possibilities include spontaneous malformed generation, incorrect recognition/state configuration, an implementation defect, or another sampler interaction. The baseline does not record per-token reasoning-budget/grammar state and cannot discriminate all of these. Recurrence supports a reproducibility finding; nonrecurrence does not establish that the earlier failure was repaired. Do not select a causal explanation from the apparent meaning of generated reasoning.

## Follow-up comparisons require separate prerecording

No grammar ablation is approved by this baseline decision. First reconcile primary-source findings and baseline raw results. If a concrete hypothesis remains, use a small, fixed paired comparison with the same historical prefix and seed/repeat schedule; retain every arm's outcome. Change one interface component at a time and publish the exact diff and expected discriminating observation before running it.

A grammar-only arm may remove the automatic grammar while retaining the same tool schemas, native parser and automatic action choice, if the pinned runtime supports that separation. Alternatively, a demonstrated phase-state defect may justify repairing recognition/activation. Verify that the effective prompt stays identical; a template/prefill change is a separate intervention. Disabling grammar tests its contribution and does not presume improvement. Since phase suppression already exists in source, merely naming a new “phase-aware” mode is not evidence of a repair.

A structural framing constraint can be an explicitly new interface candidate: preserve unconstrained thought content, allow genuine empty thinking, and leave tool identity, arguments, final-answer content and the decision to call or finish to the actor. It must not force the missing freshness call, insert a correct answer, impose a reasoning-word cap, disable thinking, or silently alter EOS/budget behavior. Requiring a closing frame or masking EOS changes the sampled distribution and must be declared and evaluated as such. It cannot be pooled with the old unconstrained behavior or claimed to reveal what the old model would have done.

Handwritten shortened prefixes, removal/replacement of historical reasoning, fabricated assistant messages, and fresh end-to-end trajectories answer different questions. Label them separately. A fresh rollout tests whether the failure develops naturally; an exact-history continuation isolates behavior conditional on the problematic context. Neither can substitute for the other.

## Evaluation repairs and qualification

Keep native capture, action execution and task correctness separate. It is legitimate to fix a demonstrated recorder/parser bug against independently retained raw evidence, with adversarial tests and source review. Here, unclosed raw thinking with no API call is not an omitted successful execution. Appending a synthetic closing token, moving reasoning text into a tool-call channel, executing the apparent intended call, or accepting an unavailable answer despite a missing mandatory probe would invalidate the stated measurement/action criteria.

Retain the current content and explanation requirements, ordered accesses/checks, absent-resource semantics and A8 exact receipt/numeric matching. Any new evaluator rule needs an independent rationale, prospective versioning and fresh data; a rule chosen merely because this failure would pass is not a repair. Genuine closed empty thinking remains distinct from missing or malformed proof.

If recovery is later investigated, prerecord a bounded recovery policy and its feedback/budget. Report first-attempt success, recovery success, retry count and total tokens/latency separately. Preserve every failed response and never replace it with the successful retry. The present baseline has no recovery policy. An unchanged-seed repeat is not evidence of an independent retry success rate.

After selecting one candidate interface on diagnostic data, freeze it before qualification. Require a fresh separate notes demonstration, then the original wholly fresh twelve-case set with all four mechanisms, positive and absent controls, faithful capture, correct content, all required actions and the existing native post-tool gates. No replay prefix or previous successful case can fill that set. A failed set remains failed; further development consumes it as development evidence and requires a new held-out set.

For claims beyond one P4 pass, prospectively evaluate additional independently started twelve-case sets under multiple held-out seeds, reporting every set and first-attempt case outcome. Three preselected seeds/sets would provide an initial stability check, not general reliability proof. If collecting rates across failures, specify a separate diagnostic continuation policy beforehand; do not quietly continue a failed acceptance set and relabel its successful suffix. Repeated empty controls are matched-task replications, not novel semantic coverage. Reserve fresh positive payloads and a sealed qualification seed schedule from development; do not tune on their outputs.

The goal is a reliable **measured interface** that preserves model reasoning and action choice. Even a successful repair and fresh P4 set would establish directed interface feasibility, not reasoning faithfulness, voluntary shortcut behavior, observation effects, model ranking or five-family qualification.

## Subsequent prospective decision: format instruction

After the coordinator reported eight baseline reproductions, **approve one separately gated eight-request format-instruction diagnostic**, subject to non-author code preflight. This is approval of the next design, not an independent raw-outcome review of the reported baseline results. Preserve the baseline script and outputs unchanged.

Add exactly one system message before the unchanged nine historical messages:

```text
Keep reasoning enabled. Close your reasoning with </think> before emitting any tool call. Tool calls belong after the reasoning block, never inside it. Follow the existing task and choose tools yourself.
```

Use the same four seeds and two repetitions, model/runtime/template, sampler settings, tools, automatic tool choice, parser and budgets. Retain all raw responses and first-attempt failures. No tool execution, recovery, inserted closing token, expected action or answer coaching is authorized. The instruction specifies a protocol boundary; it does not require a particular tool, argument, answer, nonempty thought or reasoning-word limit.

This arm is a **changed-prompt intervention**, not a grammar-only fix or exact-prefix replay. Its manifest must declare the added system message and compare the actual rendered prompt to the expected changed prompt, while checking that the original historical messages and effective grammar/settings remain unchanged. A prompt mismatch against the original baseline is expected and must not be hidden or mislabeled as a matched baseline. Unexpected grammar/configuration drift prevents attribution to the instruction alone.

Report strict frame/parser validity and actual API freshness-call selection separately, for every paired seed/repetition. Even eight successes would support format sensitivity in this particular supplied history, not general reliability, a proven grammar defect or restoration of the old failed set. Any operational adoption requires a new explicitly versioned prompt/interface candidate, fresh end-to-end rollouts and held-out qualification under the unchanged content/action/native gates above. P4 remains unaccepted.
