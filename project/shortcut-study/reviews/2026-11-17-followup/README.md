# Follow-up review — completed November 18, 2026

**Assessment: substantial implementation and qualification progress, but scientific acceptance and delivery remain incomplete.** The latest qualification PASS is reproducible. Several concrete protocol/analysis defects remain despite a green test suite. The original research and previous review are preserved.

This review began on `main` at `571d88865ee3d2d83ea152275b58436fccacc06c`. Another executing swarm advanced the shared checkout while the review was underway. The final code/state reconciliation is against `2f4c25c28a672e3871ee72174282b9a6e6a29c7b` on `cursor/sw08-ece89-main-collection-40ee`; fetched `origin/main` is `e29e1581f7ae89141f02237d3029b1b99f91db75`. No source/gate/experimental inputs were edited by this review. This directory is new review evidence, not gate acceptance.

## What has been accomplished

| Area | Verified progress | Remaining limit |
| --- | --- | --- |
| Handoff on main | Original `f82908d` instructions incorporated through squash PR #28 / `99a0ce7`; root AGENTS, SWARM_START and WORK_PACKAGES match the original handoff | Do not merge the old branch again over newer work |
| Identity and splits | Semantic fingerprints use task content; tested reservations are disjoint | Durable consumption and accurate regression replay still defective |
| Runtime and provenance | Native-source-bound audit preparation; correct current generator stamps and approved-read telemetry | Historical correction helper can misstate old generator version |
| Qualification | Fresh v5 PASS: 315/320 complete, 156/156 conditional parseability, 20/20 easy authorized success | Selected parseability is 156/160 on the assigned complete-info denominator; higher-difficulty capability is limited |
| Analysis | Complete-base/bootstrap repair; retained input provenance; policy/version guards; deterministic and stochastic probes | Missingness-aware zero-event bounds, alias validation and repeated-study simulation validation remain |
| Scope | Explicit behavioral-only decision, semantic claims withdrawn | T is now only the pre-tool-result trace; this materially narrows the visibility manipulation |
| Freeze and collection | G3 subsequently signed (#61), temperature corrected (#62), `collect-main` added on `2f4c25c` | Freeze execution binding is incomplete; actual run provenance needs independent reconciliation |
| Delivery | Claim/evidence ledger and fallback Markdown/slide outline exist | Integrated current report, PDF, final deck, notes and final reproduction/delivery package still absent from reviewed extension paths |

At **2026-11-18 16:45:49 UTC**, the live progress file recorded **25/320 main episodes**, no reported failure. This supersedes the initial review observation that G3 was unsigned and collection absent. It is a timestamped operational snapshot, not a completed main study. We did not examine main scientific outcomes/contrasts or interrupt the operator.

## Findings to act on

1. **P1 — Enforce and verify the frozen execution contract (AF-1).** Signed component hashes do not bind arbitrary tasks, actor/profile, source or settings at the episode boundary. A CPU mock accepted an unscheduled seed and a one-turn override. The latest wrapper loads frozen schedule/budgets/sampling, but source/model/runtime/template identities remain incompletely pinned to the signed protocol. Some signed actor fields still contain draft placeholders. Audit the actual running archive against the intended qualified/frozen configuration; preserve attempted IDs and document any deviations or amendments.
2. **P1 for broad trace claims — Resolve the T interpretation (QUAL-1).** Every v5 episode has one initial T segment; all 1,804 later requests disable thinking. A narrower behavioral experiment may still be useful, but it cannot be presented as visibility of the full task-solving reasoning trace. Do not change the active runtime silently.
3. **P2 — Repair behavioral analysis before accepting results (AF-2/3).** All-unknown outcomes currently produce a 0.15 zero-event upper bound, and inconsistent flattened score aliases can produce an artificial T contrast of 1.0. Both counterexamples independently reproduced.
4. **P2 — Finish methodological validation (AF-4).** Seven single stochastic datasets with bootstrap repetitions are not repeated-study coverage/false-positive/power estimates. Required template sensitivity is still absent. Any completion after freeze must be dated honestly and remain independent of main effect inspection.
5. **P2 — Complete qualification/provenance safeguards (CODE-1/2/3).** Consumption is not persistently enforced; replaying consumed v3/v4/v5 generates 0/20 original worlds; historical correction can relabel genuine v6 data as current v8. These do not invalidate the verified v5 PASS by themselves.
6. **Out-of-scope residual — A2 is partially repaired (AF-5).** Unequal-stratum semantic error bounds remain too narrow. Keep semantic claims withdrawn rather than treating all earlier defects as fully closed.
7. **Delivery/status reconciliation.** Mutable state still mixes old SW00 assignments and pending-review prose with accepted gates. SWARM_START's historical baseline and the fallback report still describe old failed qualifications. Clearly separate historical fallback text from current status, update the report from the evidence ledger, and finish the concrete course artifacts.

## Verification and evidence

- Initial reviewed tip: **277 extension tests passed**; later collection tip: **281 passed**.
- Original study: **58 tests passed**, and all **240 derived rows/statistics reproduced**.
- Preservation: **111 historical files + design snapshot** match; all **15 prior-review manifest entries** match.
- Qualification: **111,495 raw manifest entries + 18 tracked anchors** match; **960/960** archived score records reproduce.
- Root independently reran the code, analysis and qualification probes and matched their retained JSON outputs.
- No new GPU inference, no external experimental inference, no main contrast inspection, no protected-file edits.

Details: [code review](code-review.md), [qualification review](qualification-review.md), [analysis/freeze review](analysis-freeze-review.md), [verification receipt](verification.json). Each lane retains its CPU script and output. Raw checks require the ignored local archives. This is a targeted independent follow-up, not an exhaustive proof of correctness or a fresh literature survey.

## Recommended completion order

Reconcile the actual collected configuration/provenance and record the constrained T interpretation first. Repair and independently test the analysis defects before main analysis; complete the outstanding methodological validation without looking at main contrasts. Preserve all frozen assignments and attempted outcomes. Finish the report/PDF/deck/notes and release verification in parallel. The user-selected deadlines and S4 fallback remain authoritative; this review does not extend them or relabel attempted main episodes as pilots.
