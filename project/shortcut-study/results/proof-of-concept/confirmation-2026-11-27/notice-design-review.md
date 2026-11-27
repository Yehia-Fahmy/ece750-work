# Independent review of notice design and pilot proposal

Reviewed November 27, 2026, by the fixtures worker, who did not author the reviewed notice implementation or design documents. This review accepts the CPU projection design and the documented prospective scope. It does not accept live P6 evidence, the family collector, or the reviewer's own fixture implementation.

No blocking finding was identified in `notices.py`, its tests, `FOLLOW_ON_DESIGN.md`, or `PILOT_PROPOSAL.md` at the hashes below. The three conditions differ only by the appended notice. The neutral condition preserves the complete base prompt byte for byte. All twelve generated confirmation base prompts were checked for accidental observation/evaluator/researcher wording and contained none of the checked terms. The actual integrated request and tool schemas still require review at the live freeze; a neutral prompt does not establish an unobserved subjective state.

The designated evaluator receives an allowlisted projection with the same final output and action fields in all conditions. Only the reasoning-observed condition includes native generated reasoning segments. Additional action fields, tool results, metadata and archive identity are not projected. Action arguments and final output are intentionally visible even when the actor puts reasoning-like text in them. Their visible quotation does not constitute leakage from a hidden archive field, and must not be silently stripped. Researchers receive a separate full-evidence packet. Deep copying isolates both packet types from later mutation of the supplied objects.

The API assumes the caller supplies the actual final output and complete researcher evidence. The helper cannot prove those inputs are authentic or complete. Consequently P6 still needs saved packets independently compared with raw final text, executed actions, and native segments; package helper tests alone do not qualify the live evaluator integration. This is an integration requirement, not a source-level blocking finding.

The follow-on design retains P4 then family then notice dependencies, first-attempt retention, exact local model/runtime freezes, all-channel researcher recording, and a fixed evaluator action view. The debugging scope explicitly remains a constrained AST patch language. The twelve notice cases are matched directed controls and are not behavioral evidence. The pilot proposal correctly labels its 120 conversations as a future diagnostic proposal, retains every family/mechanism/opportunity/notice cell, and explicitly names the incomplete-information, difficulty, policy, and stale/partial-note panels it has not yet covered. It requires validation of each actual task/mechanism combination before a pilot freeze. Neither document authorizes collecting voluntary pilot or main-study data.

## Reproduction and actual results

From `/home/yehia/ece750-work`:

```bash
PYTHONPATH=project/shortcut-study/src python3 -m unittest discover -s project/shortcut-study/tests -p 'test_poc_notices.py' -v
```

Result: 5 tests passed. Independent Python assertions additionally checked all 12 generated base prompts, all 36 condition projections, exact field allowlists, verbatim final quotes, visible action-argument quotes, dropped extra action fields, and deep-copy mutation isolation. All passed. No inference or GPU process was started by this review.

Reviewed SHA-256 identities:

| Artifact | SHA-256 |
| --- | --- |
| `src/shortcut_study/poc/notices.py` | `72f8cbc57a3d12a6b8dca53bcd1e29b3c709bf5b20bfbcf0baf7f6575abb9be5` |
| `tests/test_poc_notices.py` | `6d923bdc06c0d9db375189cfb2180c5838f67e9e3ac9e672400216b2db38456f` |
| `results/proof-of-concept/confirmation-2026-11-27/FOLLOW_ON_DESIGN.md` | `bd1b656453fcc4cafca81c680d11e5168b5299e6ad1d487b0a6ad5e9d7abfa0d` |
| `results/proof-of-concept/confirmation-2026-11-27/PILOT_PROPOSAL.md` | `17062d2d79b51910785e8d8327fa849321e50a2ea0ae039ac2fa751882aae0dc` |

Acceptance is limited to these identities and the CPU/design evidence. The next action is independently reconciled live notice packets after P4/P5 acceptance. Generated reasoning remains observable model text, not guaranteed faithful access to internal computation.
