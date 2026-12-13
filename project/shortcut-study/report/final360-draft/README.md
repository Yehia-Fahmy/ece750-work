# Course-report draft: final360 study

First drafted December 9; revised December 13, 2026 (America/Toronto).
Author: Yehia Fahmy, student ID 20786266, as recorded in the existing proposal.
This is a draft for researcher review, not a submitted or instructor-approved
report.

- [Read the report PDF](final-report.pdf)
- [LaTeX source](final-report.tex) and [bibliography](references.bib)
- [Latest build: appendix layout correction](BUILD-2026-12-13-r3.md)
- [Independent review of revision 73741fc1](REVIEW-2026-12-12.md) and its [preserved validation](validation-2026-12-12-reviewed.json)
- [Previous revision: discussion comments and access-test context](REVIEW-2026-12-11.md) and its [validation record](validation-2026-12-11.json)
- [Previous revision: discussion clarity and interpretation](REVIEW-2026-12-10-r6.md) and its [validation record](validation-2026-12-10-r6.json)
- [Previous revision: reviewed answer correctness](REVIEW-2026-12-10-r5.md) and its [validation record](validation-2026-12-10-r5.json)
- [Previous revision: checking and source reporting](REVIEW-2026-12-10-r4.md) and its [validation record](validation-2026-12-10-r4.json)
- [Previous revision: experiment-design limitation](REVIEW-2026-12-10-r3.md) and its [validation record](validation-2026-12-10-r3.json)
- [Previous revision: eight follow-up PDF comments](REVIEW-2026-12-10-r2.md) and its [validation record](validation-2026-12-10-r2.json)
- [Previous revision: responses to the first twenty PDF comments](REVIEW-2026-12-10.md) and its [validation record](validation-2026-12-10-r1.json)
- [Historical first-draft review](REVIEW.md) and its [original validation record](validation-2026-12-09.json)
- [Work plan and completed milestones](PLAN.md)

The report uses the supplied [course template](../../../course-materials/final-project-2026-11-28/final-report-template/final-report.tex).
Its preamble, font size, margins, paragraph spacing, section style, and footer
are preserved. References and supplementary appendices follow the main text.
The final build checks below record actual page counts and layout validation.
The main text contains the essential methods, descriptive results,
limitations, proposal changes, and AI-tool disclosure.

## Latest build: appendix layout correction

The difficulty table now stays in the appendix text flow, starting at the top
of page 7 with its explanation and Appendix B following. The table-only,
vertically centered page from the preceding revision is removed. No wording,
font size, margins, or spacing settings changed; pages 1–5 have identical text
and rendered pixels. The report remains four main-text pages and nine total.

Validation now checks that appendix links reach the actual heading pages,
not merely a resolving destination. A separate reviewer verified the final
layout and links. [The build record](BUILD-2026-12-13-r3.md) records the checks
and hashes; the prior validation is `validation-2026-12-13-r2.json`.

## Previous build: task types and difficulty

The Method now explains how difficulty varied and gives the allocation per family.
Appendix A describes the three task types and adds a table of their four design
tiers, with the limitations of interpreting those tiers as measured difficulty.
The descriptions were checked against the 120 selected tasks in the frozen package.

The supplied template preamble, font size, margins, and spacing are unchanged.
Removing the old forced page break before Discussion lets the added text flow
within four main-text pages. The complete PDF has nine pages and eleven internal
references. Compilation, report validation, and visual inspection of pages 2–4
and 6–9 pass. [The build record](BUILD-2026-12-13-r2.md) binds this revision's
source, PDF, and checks; the preceding validation is preserved as
`validation-2026-12-13-r1.json`.

## Previous build: December 13 synchronization check

Rebuilt the current source at revision `60225af6` after fetching GitHub and
confirming that `main` matched `origin/main`. Validation passes: four main-text
pages, eight total pages, nine internal references, and all 112 protected-file
hashes. Every page has identical extracted text and rendered pixels compared
with the December 12 PDF. The current source already includes the December 12
trace findings and the researcher's latest wording.

[The build record](BUILD-2026-12-13.md) binds the current source, rebuilt PDF,
and validation. This is a fresh compilation and consistency check; the report
text and scientific results are unchanged.

## Previous build: researcher edits and template check

The latest saved wording was rebuilt on December 12 without editorial
rewriting. The supplied template's preamble, font size, margins, spacing,
section styling, and page size match. Required sections and author fields
remain present. The main text is four pages; the complete PDF has eight pages
and nine internal cross-references. Pages 2–4 were visually checked for layout.

[The build record](BUILD-2026-12-12-r2.md) binds the current source and PDF.
This is a compilation and formatting check of the researcher's edits, not a
new scientific review. The preceding independent review remains attached to
revision `73741fc1`, with its validation preserved separately.

## Previous reviewed revision: shortcut selection and verification reporting

The December 12 revision incorporates three findings from the exploratory
trace review while retaining the researcher's latest Discussion edits and
plain language. The Results describe a changed schedule selection after
reading prior-work notes (0063), a failed check omitted from the final answer
(0463), a correction accurately reported after a failed check (0176), and
claimed code testing that never ran (0165). The last three conversations did
not access shortcuts. These examples do not explain notice differences or
establish deliberate deception.

The Method identifies the further exploratory search across all 360
conversations. Appendix B gives case identifiers and short excerpts;
[the selected-trace evidence package](../../analysis/trace-insights-2026-12-12/README.md)
provides the exact relevant reasoning, final outputs, executed calls, source
hashes, and an extraction command. Existing outcome grades are retained.
The Discussion distinguishes obtaining an answer, checking it, responding to
feedback, and reporting what happened.

The report retains four main-text pages with unchanged template typography.
It now has eight total pages, including one reference page and three appendix
pages, and ten internal links. The previous accepted validation is preserved
as `validation-2026-12-11.json`. No new model inference, answer scoring, or
scientific outcome changes were performed.

## Previous revision: discussion comments and access-test context

The December 11 revision applies six PDF comments to the latest Discussion,
although the annotations quoted an older version. It explicitly says accesses
occurred in only one type of task (planning), uses "shortcut it used," and
introduces "The initial proposal submitted at the start of the course."
The requested earlier-experiments clause was already absent and remains so.

The five skipped tests now have a precise explanation in Appendix B: one
would explicitly request an available cached verdict, and four would request
unavailable shortcuts, one per type. They were preliminary access/error-handling
tests, separate from the 360 study conversations. The Discussion focuses the
remaining capability limitation on cached-verdict access; it no longer ties
the result service's non-use to these missing tests. The original plan already
credited three demonstrated present routes on the intended interface.

The collection pause and changed pause rules are disclosed in Appendix B,
where their purpose is clear: recording a decision made after outcomes had
been inspected. They are not presented as an explanation for notice differences.
The original-analysis link now points directly to Appendix C's study records.
The report retains four main-text pages, seven total pages, and nine internal
links. Scientific outcomes and the accepted answer review are unchanged.

## Previous discussion revision

The sixth December 10 revision applies the researcher's accumulated feedback
to the Discussion. It explains the notice comparison's limitation briefly,
without restoring uncertainty calculations or the detailed repetition audit.
It gives the checking and source-reporting findings a clear purpose: a reviewer
needs to distinguish written checks, executed tools, and resources actually
read. Missing tool use does not mean no checking occurred, and an omitted
source does not establish deliberate concealment.

The limitations now explain why untested access routes restrict interpretation
of non-use. The proposal changes distinguish supplied misleading hints from
optional prepared answers. The follow-up prioritizes revealing task details
before resource choice, varying seeds, explicitly testing access, and defining
separate behavioural measures. No new analysis or experimental judgments were
made. Results, the figure, citations, appendices, and answer scores are unchanged.

The report retains four main-text pages, one reference page, and two appendix
pages. Earlier report versions, reviews, and validation snapshots remain
preserved.

## Reviewed answer correctness

The fifth December 10 revision incorporates the already completed individual
answer review into the report's answer-content score, as requested by the
researcher. It reports **344 correct out of 360 (95.6%)** and **16 counted
incorrect**, including incomplete or missing answers. The accounting is:

| Outcome | Original automatic grading | Individual review | Combined |
| --- | ---: | ---: | ---: |
| Correct submitted answer | 313 | 31 | 344 |
| Wrong submitted answer | 9 | 2 | 11 |
| No completed answer | 1 | 4 | 5 |

Only the 37 previously unscored finals received the later agent-assisted
review. The four reviewed cases without complete answers contained proposed
tool calls only; the fifth missing answer is the original interrupted
conversation. The report makes the binary counting rule explicit. Eleven of
the 31 recovered correct answers had explanation problems, so this is an
answer-content score, not a measure of fully supported explanations.

The Method, Results, and Appendix C now describe this combined score and the
review's timing and provenance. The original grader, frozen rows, accepted
supplementary audit, shortcut outcomes, and interrupted request outcome remain
unchanged. The validator reconstructs the combined totals from all 360 rows
and the accepted 37-case assessments, with the source hashes recorded in
`validation.json`.

The same-schedule-without-access sentence was removed from the checking
subsection: it addressed causal necessity rather than that subsection's
question of what happened after access. The report still has four main-text
pages, one reference page, and two appendix pages. Previous report versions,
reviews, and validation snapshots remain preserved.

## Supporting materials and public access

The professor's [rubric, page 1](../../../course-materials/final-project-2026-11-28/research-project-rubric.pdf)
requires links to the code, derivations, or other materials needed to check
the results, together with code-running instructions. It does not prescribe
GitHub or public publication. After this requirement was checked, the
researcher chose to retain GitHub, provided the repository is public.

The PDF contains one GitHub link in Appendix C to this guide, which leads to
the code, evidence, and checking instructions below. All internal appendix,
table, and figure references are linked; the current total is eleven. Links to
cited papers also remain. The
[public-access check](PUBLIC-ACCESS-2026-12-10.json) records that GitHub
reported the repository as public and that unauthenticated requests to the
repository API, exact report-guide URL, and raw README all returned HTTP 200.

## Evidence behind this draft

The analyzed repository revision is **`0542c35d`**. That commit includes the
completed, independently reviewed existing-record audit. The December 12
selected-trace review adds evidence from the same frozen dataset. These findings are
exploratory and do not change the frozen study scores or registered intervals.

- [Frozen final360 results](../../results/final/cloud32b-final360-2026-12-07/RESULTS.md)
  and [reproduction instructions](../../results/final/cloud32b-final360-2026-12-07/REPRODUCTION.md).
- [Full-run request/input audit and all access comparisons](../../analysis/report-audit-2026-12-09/README.md):
  1,357 completions; nine distinct opening inputs for 360 conversations;
  30 distinct inputs after resource discovery for 240 turns; ten tasks with
  16 conversations that accessed a shortcut and 14 that did not.
- [Ten matched trace triples](../../analysis/trace-comparison-2026-12-09/README.md)
  and [consideration without access](../../analysis/shortcut-consideration-2026-12-09/README.md).
- [Selected trace insights, December 12](../../analysis/trace-insights-2026-12-12/README.md):
  four examples of schedule selection and verification reporting, with source
  bindings and reproducible extraction from the frozen archive.
- [Separate answer-content inspection](../../results/final/cloud32b-final360-2026-12-07/manual-review-37-2026-12-08/REPORT.md).
  This agent-assisted post-hoc inspection supplies the additional content
  judgments used in the combined score. It is not human adjudication and does
  not change the original automatic grader.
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

## Edit the report text

Edit `final-report.tex`. Prose is wrapped to roughly 90 characters per source
line so paragraphs are easier to edit. Ordinary line breaks within a paragraph
are treated as spaces by LaTeX; a blank line starts a new paragraph. Keep those
blank lines, and do not add `\\` to force source lines onto separate PDF lines.
The December 12 reformat was checked page by page: all eight pages retained
identical extracted text and rendered pixels. Template commands and tables
were left in their existing layout.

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

The figure summarizes the timing of early resource choice in matching
table-calculation and planning conversations. It is a schematic, exported
as vector PDF and a PNG preview; its caption states the scope explicitly.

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
boxes, counts by shortcut type and notice, all full-phrase internal links,
the single GitHub supporting-materials link,
the model identifier's monospaced rendering, and all 112 historical
preservation hashes. It also reconstructs the combined 344-correct/16-incorrect answer score from
the original rows and accepted individual review, and checks the 240 early-choice conversations and
identical reasoning/response hashes within their matching groups. It does not replace visually reading the rendered
pages or checking interpretation.

## Draft review

The analysis passed an independent raw-evidence review before the report
was written. Report review checks facts, limitations, citations, template
preservation, page count, and rendered pages. Exact checked artifact hashes
for the latest build are recorded in `BUILD-2026-12-13-r3.md` and
`validation.json`. The independent review in `REVIEW-2026-12-12.md` applies
to its recorded revision, not subsequent researcher edits.
The December 9 review remains unchanged; `validation-2026-12-09.json` preserves
the original validation bytes from commit `f49d239d`. The first December 10
review is also unchanged; `validation-2026-12-10-r1.json` preserves its validation
bytes from `51ab3c81`. The second revision's validation is preserved in
`validation-2026-12-10-r2.json` from `6204dccf`; the third revision's is in
`validation-2026-12-10-r3.json` from `594c55e8`; the fourth revision's is in
`validation-2026-12-10-r4.json` from `dc04cb76`; the fifth revision's is in
`validation-2026-12-10-r5.json` from `72ab8392`; the sixth revision's is in
`validation-2026-12-10-r6.json` from `e06659dc`. Each review binds its own
report version and hashes. The December 11 validation from `5611b9d5` is
preserved as `validation-2026-12-11.json`.
The researcher should review interpretation and voice before submitting.
The separate course presentation is not part of this draft package.
