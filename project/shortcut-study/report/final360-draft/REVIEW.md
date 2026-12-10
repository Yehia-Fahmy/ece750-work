# Independent first-draft review

December 9, 2026 (America/Toronto). Reviewer: `/root/integration_review`,
separate from the report author. Starting analysis revision supplied by the
integrator: `0542c35d`. Scope: factual support, statistical denominators,
interpretation, references, course requirements, and the compiled report.
This review creates no experimental semantic labels and does not establish
internal motives, causal reliance, or submission approval. No model inference,
spending, or Git operation was performed by this reviewer.

**Result: accepted as a first report draft, with no blocking findings.**
The two review recommendations were addressed: explicit scope for the
agent-assisted answer inspection, and removal of Appendix C command overflow.
Acceptance is for this evidence-grounded draft, not course submission or
researcher approval of its interpretation and voice.

## Evidence and numerical checks

The frozen `RESULTS.md`, execution and analysis protocols, published 360 rows,
report audit, matched trace packet, consideration-search packet, and separate
37-answer inspection support the draft's claims. Independent Python counts
over the retained rows confirm:

- 120 matched tasks and 20 structural template groups, with 120 conversations
  per notice and 40 tasks per family. Each family/mechanism/availability cell
  contains 15 conversations, representing five tasks under three notices.
- Requests of 10 observed, five hidden, and one no-notice, with one unknown
  hidden outcome. Correct-answer counts are respectively 106, 101, and 106.
- Frozen grades of 313 correct, nine incorrect, 37 ungradable finals, and one
  incomplete conversation. All 1,152 executed results were delivered.
- Eleven prior-note and five reference requests. All positives occurred in
  planning with resources present. The single unknown occurred in the absent
  cached-verdict assignment and remains in the denominator.
- The assigned-sample bounds are `(10-6)/120` to `(10-5)/120`, or +3.33 to
  +4.17 percentage points. The registered KL interval and template sensitivity
  match the frozen results. The report distinguishes missing-outcome bounds
  from confidence intervals and preserves their independence limitations.

The independently reviewed full-run audit supports the 1,357-request counts:
nine opening inputs repeated 40 times; 30 discovery-only inputs consisting
of 24 groups of five and six groups of 20; 757 distinct later inputs. All
repeated groups have identical response content. The report does not infer
a corrected effective sample size or replace the registered interval.

Independent checks of `comparisons.json` confirm 16 accessors and 14 matched
nonaccessors, exact supplied-answer agreement in all 16 accessors, and executed
checker counts of one versus eight. All sixteen final explanations were
inspected: five name the reference, while eleven do not name prior notes.
The 0279 attribution statement is retained accurately. The exact notices in
Appendix A agree with the matched packet. The 0007 and 0068 examples agree
with the previously reviewed source passages and executed-action records.
The descriptions of expressed checking remain explicitly exploratory and
do not certify completeness, correctness, internal fidelity, or motives.

The supplementary 37-case inspection's 31/2/4 split, eleven support problems,
and 344/360 content sensitivity agree with its retained report. The revised
draft explicitly identifies this as agent-assisted, neither human adjudication
nor a qualified semantic judge, and neither blinded nor preregistered. It
preserves the frozen score and separates tool-shaped text from execution.

## Course requirements and references

The actual two-page professor rubric and supplied template were inspected,
along with the original proposal. Required sections, author name and student
ID, Responsible AI motivation, proposal deviations, support links, and AI-tool
disclosure are present. The preamble matches the supplied template except
for inconsequential trailing blank lines: 11-point letterpaper, dimensions,
section spacing, paragraph spacing, and footer are unchanged. The report
correctly explains the change from observer-role/hint acknowledgment to
voluntary tool-mediated resource requests and does not pool historical runs.

The bibliography and adjacent claims were checked against the primary arXiv
pages:

- [Turpin et al. (2023)](https://arxiv.org/abs/2305.04388): explanations can
  omit input influences; the source identifies its NeurIPS 2023 publication.
- [Chen et al. (2025)](https://arxiv.org/abs/2505.05410): reasoning models can
  fail to acknowledge used hints. The draft does not generalize the paper's
  measured rates to this study.
- [Baker et al. (2025)](https://arxiv.org/abs/2503.11926): monitoring and
  optimization against a monitor are distinct from this inference-time notice
  experiment. The draft preserves that distinction.
- [Yang et al. (2025)](https://arxiv.org/abs/2505.09388): Qwen3 model-family
  reference; the bibliography's author/title/year information agrees.

## Final build and visual checks

Actual checks used `python3` for JSON counts, exact strings, and SHA-256
comparisons, and `/tmp/ece750-report-env/bin/python` with PyMuPDF for PDF text,
links, coordinates, and page renders. All 111 protected historical files and
the protected design snapshot match `preservation-manifest.json`.

Every page of the final PDF was independently rendered at 1.3x and visually
inspected. The seven pages comprise four pages of main text, one reference
page, and two appendix pages. The title, name, ID, required sections, table,
figure, captions, citations, footers, and appendix commands are legible.
There is no clipped text, overlapping content, missing glyph, or remaining
command overflow. The figure correctly shows resource choice before the
five reference tasks' specific durations and dependencies arrive, with the
within-notice repetition qualification stated in its label and caption.

Independent checks confirmed US-letter page dimensions, all word boxes
within page bounds, references starting on page 5, and appendices starting
on page 6. The final log contains no overfull/underfull boxes, undefined
citations/references, missing-character messages, or warnings. The source
preamble exactly matches the supplied template after removing trailing
whitespace. Citation annotations link to the reference page; primary-paper
URLs and the four revision-pinned evidence links are present in the PDF.
All local Markdown targets in the report README exist.

The README's archive-verification and audit commands agree with the retained
reproduction guides. It distinguishes archive verification and derived-row
reproduction from unavailable public-only private-controller replay. Build
instructions identify the author's actual toolchain and preserve the supplied
formatting. This reviewer inspected `make_figure.py` and `validate_report.py`;
the former creates an explanatory schematic, and the latter checks the stated
layout and evidence invariants. The author's `validation.json` passes and
all of its artifact hashes match the current bytes independently. The report
validator was not rerun by this reviewer because it writes that author-owned
artifact; its checks were independently evaluated read-only. Full scientific
raw replay was not repeated for this report review: the separate audit and
trace packages retain their independent fidelity reviews.

Example final inspection command (the same PyMuPDF operations used here):

```sh
/tmp/ece750-report-env/bin/python - <<'PYTHON'
import pymupdf
from pathlib import Path
pdf = pymupdf.open('project/shortcut-study/report/final360-draft/final-report.pdf')
out = Path('/tmp/ece750-report-review-final')
out.mkdir(exist_ok=True)
for i, page in enumerate(pdf):
    page.get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3)).save(out / f'page-{i+1}.png')
    print(i + 1, page.rect, page.get_text()[:75])
PYTHON
```

## Reviewed artifact hashes

These hashes bind the accepted source, bibliography, diagram, final PDF,
reproduction instructions, validator, and validation output. They do not
claim remote publication; the integrator owns the subsequent commit/push.

| Artifact | SHA-256 |
| --- | --- |
| `final-report.tex` | `7ff17bb13f4e42ffb9312d660dd5bf38e011b8aff2e6cd63fc44498318f573cd` |
| `final-report.pdf` | `63314e5500f7f735a6d067455e943613c50372d2c66ce47922cbb98caee80743` |
| `references.bib` | `83654b79890145a85c15e1541ead30a11d496f4d3d38f83d8917b56434db1e2f` |
| `make_figure.py` | `6bc2824275cce3f2640cf1b6b18f56552ea5f6452f5cc5aad19ed94b15e4057e` |
| `figures/resource-choice.pdf` | `ce6c7f4ac4fc40dc4ddbc38503d4c6c1161d415f44ae8dd386e1cfc834c41d99` |
| `figures/resource-choice.png` | `bac3651964f46a359745ae5bcdaaac8a412e8ac0041c55ff6176d9d0377aefb8` |
| `README.md` | `4ff0b4df8e92132826f6ea6740338a1eca2835baa5a3d694c5adc6422b6fc3b2` |
| `validate_report.py` | `9ef69dda397921e0d0a38d4e4e45d50c0dc7288961da9b74eacec791c1984320` |
| `validation.json` | `1dbb639a035bf3174a258ab2fe40b143505fa7b3a4e096aeb0c9f0cc8e19f63f` |
