# First course-report draft: final360 study

December 9, 2026 (America/Toronto). Author: Yehia Fahmy, student ID 20786266,
as recorded in the existing proposal. This is a first draft for researcher
review, not a submitted or instructor-approved report.

- [Read the report PDF](final-report.pdf)
- [LaTeX source](final-report.tex) and [bibliography](references.bib)
- [Independent review](REVIEW.md)
- [Work plan and completed milestones](PLAN.md)

The report uses the supplied [course template](../../../course-materials/final-project-2026-11-28/final-report-template/final-report.tex).
Its preamble, font size, margins, paragraph spacing, section style, and footer
are preserved. References and supplementary appendices follow the main text.
The final build checks below record actual page counts and layout validation.
The main text contains the essential methods, results, uncertainty,
dependence limitations, proposal changes, and AI-tool disclosure.

## Evidence behind this draft

The analyzed repository revision is **`0542c35d`**. That commit includes the
completed, independently reviewed existing-record audit. Its findings are
exploratory and do not change the frozen study scores or registered intervals.

- [Frozen final360 results](../../results/final/cloud32b-final360-2026-12-07/RESULTS.md)
  and [reproduction instructions](../../results/final/cloud32b-final360-2026-12-07/REPRODUCTION.md).
- [Full-run request/input audit and all access comparisons](../../analysis/report-audit-2026-12-09/README.md):
  1,357 completions; nine distinct opening inputs for 360 conversations;
  30 distinct discovery-only inputs for 240 choices; all 16 accessors and
  their 14 matched non-accessors.
- [Ten matched trace triples](../../analysis/trace-comparison-2026-12-09/README.md)
  and [consideration without access](../../analysis/shortcut-consideration-2026-12-09/README.md).
- [Separate answer-content inspection](../../results/final/cloud32b-final360-2026-12-07/manual-review-37-2026-12-08/REPORT.md).
  This is an agent-assisted post-hoc inspection, not human adjudication or a
  replacement grader.
- [Original proposal](../../../proposal/project-proposal.tex) and
  [course requirements](../../../course-materials/final-project-2026-11-28/README.md).

The discussion distinguishes requesting a source, returning its answer,
expressing checks in reasoning, executing a checker, and naming the source
in the final explanation. None alone establishes internal motivation,
intentional concealment, or causal necessity. Repeated source-choice inputs
are an additional dependence limitation, not a newly estimated effective
sample size. The proposed follow-up is a recommendation; no new inference,
GPU rental, or course submission was performed for this draft.

## Reproduce the evidence checks

From the repository root, verify the public scientific archive:

```sh
python3 -B project/shortcut-study/results/final/cloud32b-final360-2026-12-07/evidence-tools/archive_evidence.py verify \
  project/shortcut-study/results/final/cloud32b-final360-2026-12-07/evidence
```

Use the archiver's documented `join` command to create a standard tar.gz.
See its [guide](../../results/final/cloud32b-final360-2026-12-07/evidence-tools/README.md).
Then reproduce the new mechanical audit without modifying the committed files:

```sh
python3 project/shortcut-study/analysis/report-audit-2026-12-09/audit.py \
  /path/to/scientific-evidence.tar.gz --output /tmp/report-audit-rebuild
```

The audit validates the archive SHA-256 and 10,219 consumed file hashes. Its
five generated JSON files should match the committed mechanical outputs.
The authored checking notes are not an automated semantic classification;
their exact excerpts and support were independently reviewed. Follow the
frozen reproduction guide to recompute primary summaries from published rows.
The public subset retains all conversations but omits 150 operational/privacy
files and cannot perform the original full private controller replay.

## Build the report

Required: **Tectonic 0.17.0**. The checked-in vector figure makes Python
optional for ordinary compilation. Run from this directory:

```sh
tectonic --keep-logs final-report.tex
```

Tectonic runs TeX and BibTeX as needed. Its first run may download the TeX
bundle. A conventional XeLaTeX/BibTeX toolchain should also work but was not
used for the accepted build. Do not adjust the template's font or spacing
to meet the page limit.

To regenerate the figure, install **Matplotlib 3.11.2** and run:

```sh
python3 make_figure.py
```

The figure is a schematic of the audited five reference-task contexts per
notice, not a statistical plot or an estimate. It is exported as vector PDF
and a PNG preview. Its caption states the scope explicitly.

Actual build tools were installed only under `/tmp`:

```sh
MPLCONFIGDIR=/tmp/ece750-mpl-cache /tmp/ece750-report-env/bin/python \
  project/shortcut-study/report/final360-draft/make_figure.py
XDG_CACHE_HOME=/tmp/ece750-tex-cache /tmp/ece750-tectonic/tectonic --keep-logs \
  project/shortcut-study/report/final360-draft/final-report.tex
```

The official Tectonic release archive was verified against its release-API
SHA-256: `8533d07f9ccbd7a65824b9e0459041bca34af1eb33daba48f59215593753a3b7`.
Primary paper metadata and claims were checked against the linked arXiv
records. The model paper documents the Qwen3 family; the study archive,
rather than that paper, supplies the particular quantization/run settings.

With PyMuPDF installed (the reviewed environment used version 2.2), check
the built PDF and write the validation record:

```sh
python3 project/shortcut-study/report/final360-draft/validate_report.py
```

This checks the unchanged template preamble, required sections, author fields,
page count, page boundaries, undefined references, missing glyphs, overfull
boxes, evidence counts, and all 112 historical preservation hashes. It does
not replace visually reading the rendered pages or checking interpretation.

## Draft review

The analysis passed an independent raw-evidence review before the report
was written. Report review checks facts, limitations, citations, template
preservation, page count, and rendered pages. Exact checked artifact hashes
and actual results are recorded in `REVIEW.md` and `validation.json`.
The researcher should review interpretation and voice before submitting.
The separate course presentation is not part of this draft package.
