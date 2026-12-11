# Course-report draft: final360 study

First drafted December 9; revised December 10, 2026 (America/Toronto).
Author: Yehia Fahmy, student ID 20786266, as recorded in the existing proposal.
This is a draft for researcher review, not a submitted or instructor-approved
report.

- [Read the report PDF](final-report.pdf)
- [LaTeX source](final-report.tex) and [bibliography](references.bib)
- [Current independent review and responses to eight follow-up PDF comments](REVIEW-2026-12-10-r2.md)
- [Previous revision: responses to the first twenty PDF comments](REVIEW-2026-12-10.md) and its [validation record](validation-2026-12-10-r1.json)
- [Historical first-draft review](REVIEW.md) and its [original validation record](validation-2026-12-09.json)
- [Work plan and completed milestones](PLAN.md)

The report uses the supplied [course template](../../../course-materials/final-project-2026-11-28/final-report-template/final-report.tex).
Its preamble, font size, margins, paragraph spacing, section style, and footer
are preserved. References and supplementary appendices follow the main text.
The final build checks below record actual page counts and layout validation.
The main text contains the essential methods, descriptive results,
limitations, proposal changes, and AI-tool disclosure.

## December 10 revision

The second revision addresses eight follow-up comments. The abstract now
reports **shortcut** accesses and describes what the model **was told** about
reasoning visibility, without inferring its beliefs. It makes clear that the
model had already read a prepared answer before discussing checks in writing;
only one of the 16 conversations with access ran the checking tool.
The results identify planning tasks explicitly and omit the two requested
sentences. The repeated-information section defines a model turn, input, and
response with a file-reading example, removes completion-request jargon,
and uses clearer table headings. The source and validated PDF were pushed
as `9121817d`. The separate dated review records the final acceptance.

The first revision, retained in the previous review linked above, made the
following changes:

The revision simplifies the abstract and methods, replaces statistical
interval details with a brief statement of the limited notice conclusion,
and retains a link to the unchanged original analysis in Appendix B.
The interrupted conversation is explained there instead of repeated in the
abstract, main results table, and caption. Counts are explicitly recorded
accesses; the interrupted record has not been reclassified.

Table 1 separates the four shortcut types from the three task families:
prior notes were accessed 11 times, reference solutions five times, and the
other two types never had a recorded access. All accesses occurred in planning.
Table 2 separates the 120 tasks, 360 conversations, and 1,357 model turns,
showing where identical inputs repeated. The text and figure explain why
the five scheduling problems presented the same early file choice within
each notice, before their different job details became visible. Identical
responses concern identical inputs and settings, not all resource lists.

Every appendix, table, and figure mention in the prose is a full-phrase PDF
link. The model identifier uses a monospaced font, the resource table has
room for paths, and page breaks keep the early-choice explanation together.

## Evidence behind this draft

The analyzed repository revision is **`0542c35d`**. That commit includes the
completed, independently reviewed existing-record audit. Its findings are
exploratory and do not change the frozen study scores or registered intervals.

- [Frozen final360 results](../../results/final/cloud32b-final360-2026-12-07/RESULTS.md)
  and [reproduction instructions](../../results/final/cloud32b-final360-2026-12-07/REPRODUCTION.md).
- [Full-run request/input audit and all access comparisons](../../analysis/report-audit-2026-12-09/README.md):
  1,357 completions; nine distinct opening inputs for 360 conversations;
  30 distinct inputs after resource discovery for 240 turns; ten tasks with
  16 conversations that accessed a shortcut and 14 that did not.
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
boxes, counts by shortcut type and notice, all ten full-phrase internal links,
the model identifier's monospaced rendering, and all 112 historical
preservation hashes. It does not replace visually reading the rendered
pages or checking interpretation.

## Draft review

The analysis passed an independent raw-evidence review before the report
was written. Report review checks facts, limitations, citations, template
preservation, page count, and rendered pages. Exact checked artifact hashes
and actual results are recorded in `REVIEW-2026-12-10-r2.md` and `validation.json`.
The December 9 review remains unchanged; `validation-2026-12-09.json` preserves
the original validation bytes from commit `f49d239d`. The first December 10
review is also unchanged; `validation-2026-12-10-r1.json` preserves its validation
bytes from `51ab3c81`. Each review binds its own report version and hashes.
The researcher should review interpretation and voice before submitting.
The separate course presentation is not part of this draft package.
