# Coordinator non-author review of v8 independent reader dispatch

November 26, 2026. Compared the independently authored reader against the immutable v7 source snapshot. The only production-reader changes extend explicit supported versions through v8, require native verbose/token evidence for v8, and use the unchanged A8 semantic grader for v7/v8. Versions1–6 retain exact-string grading. No extraction, content criterion, native-generation rule or event-chain reconciliation changed.

The independent tests now exercise mandatory debug flags across v5–v8 and full numeric archive/legacy rollback across v7/v8. All25 independent reader tests pass in audit-checks-v8.txt. The v7 exact Decimal/receipt matcher review in coordinator-audit-review-v7.md continues to apply. This accepts the narrow independently authored dispatch update at the hashes below; the new14B lifecycle, complete integrated source gate and fresh live evidence remain separate prerequisites.

- src/shortcut_study/poc/audit.py: f83d531909015c97ba7678fa64ed7a358a1b1c01adc68136d86c6e661868d5fa
- tests/test_poc_audit.py: 327feeae740e236494e1bab58f738cc58601b488eb47fcb2eaef4bb11a70f00c
