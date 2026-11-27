# Coordinator non-author review of v7 independent grader

November 26, 2026. Reviewed the independent reader and test delta against the immutable v6 source snapshot. The coordinator did not author audit.py or its tests. The A8 matcher uses only the researcher case, literal receipt comparison, exactly one delimiter and bounded ASCII JSON-number grammar. Decimal construction and direct equality avoid binary floating point and context-rounded arithmetic; equality to the independently expected integer implies integral equality. Invalid/non-finite/oversized/non-JSON representations fail. The raw final answer and explanation remain distinct. Neither native reasoning nor a final explanation supplies a missing/incorrect answer.

The reader independently derives match mode/format diagnostics and every score field; it imports no production matcher. Explicit version dispatch preserves the strict v1–v6 graders. Actual earlier outcomes were reproduced unchanged by the reviewer. Mandatory raw verbose/token capture applies to v5/v6/v7; unknown capture versions reject. The previous v6 guard omission is repaired; actual v6 archived flags/raw proof were present and that run remains failed under its original numeric-format criterion.

The five new independent test methods cover exact receipt/Decimal adversarial pairs (including tiny fractional differences, huge exponents, Unicode and numeric-length limits), full raw numeric equivalents with legacy-score rollback, coordinated request-hash debug downgrade, missing explanation despite a matching answer, and unknown version. Existing raw/API reasoning mismatch, transport, route and logging fault checks remain. All 59 integrated CPU tests passed in integrated-cpu-v7.txt, including 25 independent auditor tests. CPU synthetic episodes are not live capability evidence.

Accepted this independently authored reader for fresh v7 live collection at these exact hashes. This does not grant live acceptance or retrospectively reclassify v6. The independent reviewer must still read the new demonstration and every acceptance exchange.

- src/shortcut_study/poc/audit.py: dd56597c595e7d880946aca75057ffd49e34b305626dc07f48af2f10ff2d66a3
- tests/test_poc_audit.py: 54079ecb1dcebdbbc9918fd74685ad60fa580f001bebacc9291e98b046e2a451
