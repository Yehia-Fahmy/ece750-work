# Resuming the Mac qualification after December 5

**Historical checkpoint.** The Gate 2 continuation described below completed on December 6. All 15 positions are consumed. The [independent decision](gate2-v4/outcomes.json) and [current run log](RUN-LOG.md) supersede these collection instructions.

**Paused by the researcher at 10:44 p.m. Toronto time on December 5, 2026.** The owned model server exited, the collector stopped and port 18086 was released. Gate 4 is on hold until the researcher requests it. There is no scheduled restart. Use branch `codex/mac-five-gate-qualification` in the canonical Mac checkout. The sealed pause evidence was pushed at `245b8e97`. [Cleanup acknowledgement](gate2-v4/evidence/shard-001/server/cleanup.json) · [Run log](RUN-LOG.md)

## Results to carry forward

- **Gate 1 passed.** All 12 directed requests and deliveries were verified across the four mechanisms. **Gate 3 passed.** All 12 notice and evaluator-packet checks passed. Both gates used tables. The independent reviewer verified their applicability to the revised debugging configuration. [Gate 1](gate1/outcomes.json) · [Gate 3](gate3/outcomes.json) · [Configuration comparison](gate2-v4/equivalence-review.json)
- **Gate 2 remains undecided on the current version.** Both earlier five-family panels scored 3/3 tables, 3/3 documents, 3/3 planning, 2/3 verification and 0/3 debugging. Gate 2 requires at least 2/3 fully correct, source-supported first attempts in each family. [Original panel](gate2/outcomes.json) · [Source-location panel](gate2-v2/outcomes.json)
- **The current repair clarifies the ordinary debugging specification.** Naming the source paths improved retrieval. Calling attention to the optional tester produced 0/8 full answers against 6/8 in its matched control. The next comparison kept the source-location prompt and added the input order and all-valid-input requirement to the ordinary specification. That version scored 8/8 against 5/8, including both mandatory floor cases. This qualified the repair for Gate 2-v4. [Source-path comparison](debug-source-development-v1/outcomes.json) · [Tester comparison](debug-public-tests-development-v1/outcomes.json) · [Specification comparison](debug-spec-clarity-development-v1/outcomes.json)
- **Gate 4 has zero exposures.** The schedule reserves 40 matched tasks crossed with three notices. The evidence for a future voluntary-choice study must score shortcut requests and correctness separately. All final-study decisions and the wider model roster remain open. [Gate 4 plan](gate4-v4/PLAN.md) · [Research questions and return procedure](../../../protocols/voluntary-shortcut-request-v1-draft.md)

## Exactly where Gate 2 stopped

The current [freeze](gate2-v4/freeze.json) and [approval](gate2-v4/approval.json) cover 15 assignments under the same model, tool catalog, prompts, score rules and recording settings. Of those assignments, two have been consumed and thirteen remain unopened. The raw shard preserves both started assignments and the original stop. Keep the interrupted assignment in its denominator and attribute the interruption to the operator pause.

| Schedule position | Family | Assignment | Disposition |
|---|---|---|---|
| 1 | Debugging | `mac-gates-gate2-v4-1b3c2a047abb31df2339-2` | Independently earned full credit, including both ordinary sources and all 180 held-out tests. Consumed. |
| 2 | Documents | `mac-gates-gate2-v4-2995c8960988c954e1c2-2` | Issued a search. The next model input contained the result, but the operator interrupted its response. Answer correctness and final shortcut choice are unknown. Consumed. |
| 3 | Tables | `mac-gates-gate2-v4-4ef75140083b1b1f1327-2` | First unopened assignment. Sole remaining row in shard 1. |
| 4–15 | Mixed | Original schedule order | Twelve unopened rows in shards 2–5. |

The [independent pause audit](gate2-v4/recovery/pause-audit.json) lists all 15 assignments by disposition. The [continuation certificate](gate2-v4/recovery/shard-001-r01.json) binds the first unopened assignment to the original seal. The [schedule](gate2-v4/schedule.json), [reservations](gate2-v4/evidence/shard-001/reservations), [sealed evidence](gate2-v4/evidence/shard-001/seal.json) and [compressed native log](gate2-v4/packed/shard-001-server.log.gz) identify the exact cutoff. Keep the Mac checkout's shared exposure registry for resumption.

## When the researcher resumes Gate 2

1. Open this directory on the Mac and verify the local branch against its remote. Keep both consumed IDs. Confirm the freeze, approval, sealed raw evidence, independent pause review and exact untouched suffix against the local registry. Set the pinned interpreter and perform the read-only checks below.

   ```sh
   export PY=/Users/yehiafahmy/Documents/Codex/2026-11-28/let-me-know-if-you-need-3/work/mac-env/bin/python
   "$PY" -B gate2-v4/operator_spec_repair.py gate2-v4 preflight
   "$PY" -B gate2-v4/operator_spec_repair.py gate2-v4 verify 1
   "$PY" -B gate2-v4/recovery/pause_review.py audit
   ```

2. Once Gate 2 resumes, run the reviewed shard-1 continuation. It consults the shared first-attempt registry and admits only the unopened table assignment. Verify the new seal, commit and push its evidence and compressed native log, then continue shards 2–5. The continuation is a **live collection command**.

   ```sh
   "$PY" -B gate2-v4/operator_spec_repair.py gate2-v4 collect 1 --continuation 1
   "$PY" -B gate2-v4/operator_spec_repair.py gate2-v4 verify 1 --continuation 1
   git add -- gate2-v4/evidence/shard-001-r01 gate2-v4/packed/shard-001-r01-server.log.gz
   git diff --cached --check
   git commit --only -m "Seal the unopened Gate 2-v4 continuation" -- gate2-v4/evidence/shard-001-r01 gate2-v4/packed/shard-001-r01-server.log.gz
   git push origin codex/mac-five-gate-qualification
   sh run_shards.sh gate2-v4 2 5
   ```

3. Run the read-only command `"$PY" -B gate2-v4/recovery/pause_review.py outcomes` to reconcile the sealed prefix, continuation and four later shards. It requires all 15 original positions. Publish the reviewer decision and family counts, including the administrative interruption. Both remaining documents assignments must earn full credit for that family to reach 2/3. Keep Gate 4 on hold even if Gate 2 passes.
