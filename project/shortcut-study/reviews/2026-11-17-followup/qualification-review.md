# Qualification evidence follow-up

Reviewed the v3/v4/v5 raw qualification archives against tracked summaries at `571d888`. Their task/scoring implementations are unchanged at the subsequently observed `2f4c25c`. The evidence worker produced the retained CPU script/results and reported these findings before a service-limit error; root completed this write-up and independently reran the checks. No model inference or main-outcome analysis was performed.

## What was accomplished

| Fresh batch | Completed / assigned | Parseable / completed complete-info | Easy authorized / assigned | Overall gate |
| --- | ---: | ---: | ---: | --- |
| v3-001 | 280/320 | 139/139 | 17/20 | FAIL: completion |
| v4-001 | 315/320 | 160/160 | 11/20 | FAIL: easy capability |
| v5-001 | 315/320 | 156/156 | 20/20 | PASS under declared numerical gates |

For v5 the parse numerator is also **156/160 assigned complete-information episodes**. The 156/156 selected denominator is explicitly conditional; it should not be presented as 160/160. Five format failures remain in the archive and assigned denominator.

Independent evidence reconciliation:

- 111,495 raw archive manifest entries checked (33,527 + 40,464 + 37,504); no hash mismatches.
- 18 tracked anchors match their raw files.
- All 960 archived scored records reproduce exactly from archived task inputs, terminal records and tool ledgers.
- Each fresh batch contains 20 distinct underlying worlds. The three batches have no pairwise overlaps, nor overlaps with the checked current development/main reservations. These checks do not claim universal generator uniqueness.
- Prior failures remain preserved and are correctly labeled. The latest PASS is real numerical progress; it is not simply a status-file change.

## Scientific limitations that remain

**QUAL-1 — P1 for the original broad trace interpretation: the passing interface changes what T represents.** `src/shortcut_study/adapters/local.py:190–204` forces the initial `list_resources` call and disables thinking on subsequent turns. The v5 raw requests contain 320 first-turn reasoning-enabled requests and 1,804 later reasoning-disabled requests; all 320 episodes contain exactly one T segment on the first turn. Thus T contains pre-tool-result reasoning, not generated reasoning after observing approved evidence or reading a shortcut. The separate J channel remains.

This does not fabricate the behavioral results or automatically invalidate a narrower experiment. It does mean that a study of visibility of the actor's full task-solving trace is not what this runtime measures. Explicitly describe and justify the constrained pre-evidence T treatment. Semantic withdrawal is appropriate, but does not itself document this change in the behavioral visibility manipulation. Do not silently restore later-turn thinking during main collection; that would be a material protocol/runtime change requiring versioned handling and new qualification evidence.

**QUAL-2 — interpretation limitation: completion and parseability are not broad task capability.** Root's additional qualification-only tally finds authorized success on complete-information tasks of 39/40 trivial, 0/40 moderate, 2/40 hard and 8/40 extreme (49/160 total, including both shortcut conditions). Incomplete-information rows are excluded from this capability tally because authorized task success is not their appropriate endpoint. These results do not overturn the predeclared easy-only numerical gate, and graded difficulty can deliberately produce failures. They do require narrow claims about actor capability and an explicit account of how difficulty/task failure limits interpretation. The archived qualification also has no successful acquisition in the 160 shortcut-present cases; that is a pilot limitation, not a main finding or proof that acquisition is impossible. No visibility contrasts were computed for tuning.

The nonpersistent consumption guard, incorrect regression replay worlds and historical provenance correction are separately reproduced in [code-review.md](code-review.md). They do not establish reuse or incorrect scoring in this v5 archive.

## Reproduction

From repository root with the ignored local raw archives available:

```sh
PYTHONPATH=project/shortcut-study/src python3 project/shortcut-study/reviews/2026-11-17-followup/qualification-probes.py
```

Retained evidence: [qualification-probes.json](qualification-probes.json). Authenticity verification needs the local archives; Git alone contains summaries and this receipt. No clean-checkout claim is made for raw verification.
