# Report revision after twenty PDF comments

December 10, 2026 (America/Toronto). Starting main revision: `f49d239d`.
Author/integrator: primary agent. Independent reviewer: `integration_review`,
as required by the extension's AGENTS.md. This work changes report presentation,
not study outcomes, task inputs, or the original statistical analysis.

## Changes

- Simplified the abstract and removed the unknown-outcome, planning-only,
  and confidence-interval details from it.
- Replaced technical statistical discussion with a brief descriptive
  conclusion. The original analysis remains linked in Appendix B. That
  appendix explains the incomplete conversation without recoding it as a
  completed choice to avoid a shortcut.
- Added a table showing all four shortcut types: prior notes 11, reference
  solutions 5, result service 0, cached verdict 0. Distinguished these from
  the three task families; all accesses occurred in planning.
- Defined a completion request and distinguished 120 tasks, 360 conversations,
  and 1,357 model responses. Added a repeated-input table, explained seed
  reuse, and clarified that different resource lists are different inputs.
- Simplified the five scheduling examples and the sequence diagram: the
  model chose files before seeing the different jobs, durations, and ordering
  rules. Repeated early choices do not provide five task-informed explanations.
- Linked every prose mention of an appendix, table, and figure. Corrected
  the model identifier's font and widened the appendix's resource-path column.
- Preserved the December 9 review and copied its original validation bytes
  to `validation-2026-12-09.json`. The new dated review maps all twenty comments.

## Build and verification

Commands run from the repository root:

```sh
MPLCONFIGDIR=/tmp/ece750-mpl-cache /tmp/ece750-report-env/bin/python project/shortcut-study/report/final360-draft/make_figure.py
XDG_CACHE_HOME=/tmp/ece750-tex-cache /tmp/ece750-tectonic/tectonic --keep-logs project/shortcut-study/report/final360-draft/final-report.tex
/tmp/ece750-report-env/bin/python project/shortcut-study/report/final360-draft/validate_report.py
git diff --check
```

The final PDF has seven US-letter pages: four main-text pages, one reference
page, and two appendix pages. The template preamble is unchanged. There are
no overfull boxes, missing characters, or undefined citations/references.
All ten full-phrase internal links resolve to the intended destination;
`Q4_K_M` renders in a monospaced font. The validator checks the shortcut
counts against frozen rows and confirms all 112 protected hashes.

Both author and independent reviewer inspected all rendered pages. The
reviewer independently regrouped the existing request audit to check the
new repetition table and checked all twenty comment responses. See
[dated acceptance and hashes](../report/final360-draft/REVIEW-2026-12-10.md)
and [validation](../report/final360-draft/validation.json).

PDF SHA-256:
`e19bf914e8a64bb37c48a6ca049f743207fe28a9a2484d375728c832f4100d6e`.

## Git and next action

The source, figure, built PDF, validator, and validation records were committed
and pushed to `main` as `612658f4`. The completion commit adds this handoff,
the dated independent review, and navigation/progress updates. Historical
reviews, evidence, assets, and worktrees remain intact.

The next step is researcher review of the revised draft. No new model
inference, rental, grading, or course submission was performed. The separate
presentation remains outside this revision.
