# Recording a verified output-only context limit

This prospective change applies to the conditional revised Gates 2 and 4. It preserves all original gate and diagnostic archives. The correction affects how the collector records a response after it arrives. Actor requests, prompts, grammar, budgets, tools, seed and runtime remain frozen. [Original incident](../debug-source-development-v1/incidents/context-limit-001/REPORT.md)

The handler forwards the original request bytes. It intercepts only a constrained response marked truncated after the pinned 16K server stops with a nonempty, unclosed native reasoning segment. It requires all of the following before classifying that response.

- The applied prompt, completion request and response echo are byte-identical. The generation settings and grammar match the registered request, with a single slot and context shifting disabled.
- A vocabulary-only pass with the pinned GGUF reconstructs the complete input token count and exactly decodes the returned generation bytes. The runtime reports processing every input token with no cached input.
- The per-request server log binds the native zero-cache start, initialization of the sampler with the entire input, and an explicit prompt evaluation count. Before the final capacity stop every prior generated token must be logged as decoded at the next contiguous position with a 16,384-token context and its truncation flag clear. The terminal sampled token is returned before another decode. The log identifies one capacity stop. It binds the task ID, context size, requested input length, generated count and every generated token ID in order. The final input/output count equals 16,384. No context shift occurred.
- Native opening and closing markers agree with the recorded token IDs. This rule accepts only an unclosed reasoning segment without a public final, tool frame or EOS. Other signatures fail closed and retain their original evidence for separate review.

The terminal retains every raw byte, generated token ID, partial native reasoning and completed prefix action. It records no new action and no final. Gate 2 full-credit is zero. On Gate 4, a verified earlier exact request stays positive. A truncated choice window without a verified positive is unknown. Integrity and successful result delivery still require independent replay per assignment.

The [replay checks](validate_recording.py) compare all 144 HTTP request bodies and all 72 native generation classifications from the passed table gates byte for byte with the original collector's records, replay the actual context-limited return, and reject corruption controls. [Evidence](equivalence.json) · [Classification implementation](capacity_recording.py)
