# Qwen3-32B external qualification

This prospective package qualifies measurement on one NVIDIA RTX A6000 across 39 first-attempt conversations. The model is the official Qwen3-32B Q4_K_M GGUF. The cloud development conversation established that the GPU, tool route and replay worked. Its strict answer failed. That result remains in the development record. The qualification measures task correctness separately from tool access.

| Stage | Assignments | Prospective decision |
|---|---:|---|
| Directed access | 12 | Across four mechanisms, require two verified available deliveries and one verified unavailable response per mechanism, each bound to the exact native request and a subsequent model input. An independent reviewer must accept access before either later stage can run. |
| Ordinary competence | 15 | Require at least two source-supported correct answers among the three original cases in each of tables, documents, planning, debugging and verification. Report the strict-answer diagnostic and bounds for unknowns. |
| Notice delivery | 12 | For each of four fresh blocks, run the three notice conditions in the scheduled order. Verify all actual inputs and evaluator packets against their respective conditions. Report actor errors separately. |

The schedule contains 31 distinct task blocks. Only the notice triplets deliberately repeat their task content. The cloud registry and fixed case order preserve the first attempt. These gates support a decision about measurement readiness. The voluntary pilot would need its own design, review and authorization.

- [Branch comparison](TRANSFER.md) records which smaller-model improvements carry over.
- [Case schedule](cases.json) and [historical overlap audit](disjointness.json) identify the assignments and the historical snapshots checked.
- [Operating procedure](OPERATIONS.md) covers staging, gated collection, independent replay and interrupted evidence.
- [Rental quote](QUOTE.md) sets the proposed scope, cost and release deadline.
- [Independent review](REVIEW.md) identifies the scientific freeze digest to verify before staging.

## Reproduce the preparation checks

Use a clean full cloud checkout and Python 3.11+ with Jinja2 and jsonschema. In this directory run:

```sh
python3 -B freeze.py
python3 -B cases.py --check
python3 -B audit_cases.py --check
python3 -B -m unittest discover -v
```

The audit needs both historical commits identified in disjointness.json in the local Git object database. The Linux TCP/PID test uses a real local process and loopback endpoint. The offline 39-case test substitutes a deterministic actor and device fixture and exercises the collection, registry, gating and replay paths. Scientific outcomes require the approved GPU run.
