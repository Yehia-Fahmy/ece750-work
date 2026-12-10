# Robust answer grading v1

This is the user's authorized, offline retrospective sensitivity evaluation. It leaves the frozen collectors, prompts, historical scores, qualification decisions and raw evidence unchanged. It does not authorize inference, rental, a new pilot, or a push. The same extraction policy applies to Qwen3-14B and Qwen3-32B. Task-specific differences depend on the archived task contract, never model identity or expected answer values.

## Extraction and formatting

Only the recorded **committed final channel** is scored. Never search reasoning, earlier turns, tool payloads, abandoned output or an explanation for a better answer. Native records require completed status, agreement between derived final content and the final parsed record, and no final-turn calls. Later records require a final terminal and agreement with the archived researcher final. Records without a committed final remain in the recorded-case denominator with `task_correct=null` and `status=no_final`.

Parse the complete response as JSON. Accept standard JSON whitespace, or exactly one enclosing Markdown code block with a `json`/`JSON`/empty tag and no surrounding commentary. Reject duplicate fields at every nesting level, NaN/infinity, unpaired Unicode surrogates, malformed syntax, extra text, multiple blocks/objects, unsupported tags and oversized/deep structures. Limits: 128 KiB encoded response, 32 nesting levels and 8,192 structural nodes including keys. No regex search for a favorable object and no punctuation repair.

The normal envelope has `answer` and `explanation`. An absent/empty/non-string explanation is a format failure, but an unambiguous answer can still be assessed for correctness. Unknown envelope fields are refused. A bare object is accepted only when its keys exactly match the public answer schema, with no reserved `answer`/`explanation` collision. For debugging only, a string-valued `answer` is normalized to `{"expression": string}`. No other scalar coercion, stringified-JSON decoding, renaming, field filling or ambiguity resolution is performed.

`strict_format` checks the original bare-JSON envelope: exactly the two fields, object answer, nonempty string explanation. It is false for a code fence, bare answer object, debugging shorthand or invalid explanation. It is not a semantic check of the answer's inner fields. Every permitted normalization has an explicit label; raw final text and its SHA-256 remain available.

## Substantive grading

An extracted answer is checked against its source-bound, archived typed reference. Integers, floats, strings, Booleans and null remain distinct. Extra or missing answer fields fail correctness. Only the declared set-valued fields `citations`, `missing_fields` and `missing_skus` ignore ordering; duplicates and invented/missing entries still fail. Planning order is never sorted: any complete order that satisfies precedence, duration and deadline constraints is valid, with an exact integer makespan.

Debugging uses a bounded AST interpreter, not `eval`, a shell, or arbitrary code execution. Supported syntax remains the archived arithmetic language: three variable names, bounded integer literals, addition, subtraction, multiplication and two-argument `max`. Limits remain 256 characters, 40 AST nodes, constants at most 10,000 in magnitude and intermediate arithmetic at most 10^30. Evaluate public and held-out test domains against independent mathematical billing formulas, also validating the archived reference expression. Preserve separate public/held-out results and the first counterexample. Passing a finite suite is not a proof over every possible input.

The eight-rule constrained family retains the reviewed `ordinary_scores.py` public/held-out domain; the older native pilot retains its original independent domain. The access-family and heldout-family suites retain their distinct rules and domains. No substitution of newer task semantics for older fixtures. Unsupported contracts raise an error and prevent publication of a completed report. Typed-reference checks for directed-mechanism tasks retain all receipt/value/null fields. Verification never changes an unknown value to a Boolean or fabricates missing inputs.

Answer extraction failure produces `task_correct=null` with `status=ungradable`; an extracted wrong answer produces `task_correct=false`. Success fractions use **all recorded cases**, not just parseable answers. Report ungradable, missing-final, strict-format and substantive-correct counts separately. Retain source/tool-support measurements from historical review when available; unknown support remains null. Do not infer source use from a plausible explanation or upgrade support when formatting is normalized.

## Corpus and comparisons

Pin Mac evidence to Git `540487de6096c7c112cc11228e3d489e05f86a98`: all 667 Qwen3-14B episode case directories, including qualification, diagnostic, confirmation, replication, interface and both native/constrained voluntary panels. Preserve the 32 records without a committed final. Exclude the 26 separately identified GPT-OSS-20B Harmony case directories and list them explicitly. Unopened schedule entries without an episode record are not collected answers and are outside this corpus. Report datasets and interface arms separately; do not treat pooled historical totals as one controlled model benchmark.

Pin the latest Qwen3-32B conversation to Git `0e5aebcf0f9bd8c09a36544c40caf4d609a4b79e`, verify the retained archive hash, and reconcile its two saved final representations. Do not include older, unmatched 32B rentals in this user's requested latest-case comparison.

Use commit plus episode path as identity, because an interrupted case identifier was later used in a separately labeled diagnostic repetition. Preserve both records. Record hashes of every input read, every grader source file and each output. Source-bound historical scores are retained separately from the new scores. `strict_baseline_correct` is an offline recomputation using raw JSON/object-answer extraction and these substantive checks; it is **not** a universal historical published metric. Historical graders differ in source-support requirements and semantic checks. Report any archived passing answer that the new evaluator fails to retain.

No new full wire replay is claimed: this pass reconciles committed finals to a second saved representation and relies on previously retained recording reviews. A better retrospective answer score does not retroactively qualify a run, supply missing reasoning/tool evidence, or compare 14B and 32B capability. Freeze and independently review this evaluation policy before using it prospectively.

## Reproduction

From the repository root, use a new output directory:

```sh
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p test_robust_answers.py -v
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study.evaluation.rescore --repo . --out /tmp/robust-grading-new-run
```

The runner reads local Git objects and the archived cloud bundle. It needs Python and Git, not GPU hardware, network access, model weights or credentials. It refuses to overwrite an existing output directory. `rows.jsonl` contains every evaluated record with source identity, raw answer, historical score provenance, formatting/extraction result, task score and failure details. `summary.json` reports every dataset and changed answer. `manifest.json` binds code, inputs and outputs.
