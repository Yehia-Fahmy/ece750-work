# ECE 750T — Responsible AI

Course work for ECE 750T at the University of Waterloo, Fall 2026.

**Research agents:** start with the [November 26 checkpoint](project/shortcut-study/checkpoints/2026-11-26-scientific-reset.md), [current research plan](project/shortcut-study/RESEARCH_PLAN.md), and [assignment state](project/shortcut-study/state.json). The [latest notice check and easy task report](project/shortcut-study/results/proof-of-concept/notice-check-2026-11-27/REPORT.md) records accepted directed observation checks and the remaining live task-validation work. Scientific validity takes priority; earlier deadline-driven fallback instructions are historical.

Instructor: Prof. Elliot Creager. TAs: Chenghao Tan and Ambreesh Parthasarathy.

Class meets Fridays, 1:00–3:50pm, in PSE 4053. Office hours are by appointment in EIT 3116. Announcements and files are on LEARN. Lectures are not recorded. Written work goes to both Crowdmark and LEARN Dropbox unless a handout says otherwise, and is due at 11:59pm ET on the stated date. The Week 1 slides say late submissions are not accepted except where an accommodation applies. Published no-penalty windows apply to the proposal through October 12 and to the final report and presentation through December 15. The final report and presentation go to LEARN Dropbox only.

Dates and weights below come from the October 3 LEARN materials in this repo, updated with the instructor’s clarification in course discussion question #16 ("Clarification on Project Presentation and Report Deadlines"), supplied November 14, 2026, and the [final-project rubric and template received November 28](project/course-materials/final-project-2026-11-28/README.md). The new final-project materials supersede the earlier report date and presentation arrangements. Where a calendar date is inferred from the week numbering, the UW Fall 2026 calendar, and the dates the handouts do print, it is marked as expected.

## Mark breakdown

| Component | Weight | Who is marked |
| --- | ---: | --- |
| Paper presentation and discussion | 15% | Group of 3, shared |
| Micro-survey | 5% | Group of 3, shared |
| Assignment 1: Fairness | 10% | Individual |
| Assignment 2: Documentation audit | 10% | Individual |
| Midterm exam | 10% | Individual |
| Research project | 50% | Individual |
| **Total** | **100%** | |

The 15% presentation mark is 10% for the presentation and 5% for discussion facilitation.

The research project is split as follows:

| Piece | Course weight | Handout marks |
| --- | ---: | --- |
| Proposal | 5% | 20 |
| Final report | 35% | 35 |
| Presentation | 10% | 10 |

Assignment handouts use their own point totals, then scale to the course weight: Assignment 1 is 40 points, Assignment 2 is 40 points, and the proposal is 20 points (19 across the eight questions, plus 1 for writing, citations, and format).

## Deliverables and due dates

| Deliverable | Weight | Due | Notes |
| --- | ---: | --- | --- |
| Assignment 1 | 10% | Thu Oct 2, 11:59pm ET | Released Fri Sep 18. Coding plus written solutions. Submit the PDF to Crowdmark and LEARN, and `a1-code.zip` to LEARN. Work is in [`assignments/a1/`](assignments/a1/). |
| Project proposal | 5% | Fri Oct 9, 11:59pm ET | Confirmed. No-penalty extension through Mon Oct 12, 11:59pm ET; no request needed. At most 2 pages, excluding references. Same PDF to Crowdmark and LEARN. Template is in [`project/proposal-template/`](project/proposal-template/). |
| Assignment 2 | 10% | Mon Oct 19, 11:59pm ET | Confirmed. Released Fri Oct 3. Executive summary of at most 2 pages. Crowdmark gets screenshots of each section; LEARN gets the full PDF (zip supplements with it if you have any). Work is in [`assignments/a2/`](assignments/a2/). |
| Midterm exam | 10% | Fri Oct 23, in class | Confirmed. Covers Weeks 1–5: conceptual questions and worked problems. The prof lecture is replaced by the exam. |
| Group paper presentation | 15% | Your sign-up Friday | Sign-up sheet was still TBA in the Week 1 slides. Email slides as a PDF before class. Email Markdown discussion notes by the Monday after that class. 28–30 minutes, including discussion. |
| Micro-survey | 5% | Fri Nov 27 | Confirmed due date. One submission per group. Compare your paper with two others from that week’s list, and include a contribution statement. |
| Project presentation | 10% | Tue Dec 8, 2026, 11:59pm ET | Individual recorded video, at most 5 minutes. LEARN Dropbox only. No-late-penalty extension through Tue Dec 15, 11:59pm ET. |
| Project report | 35% | Tue Dec 8, 2026, 11:59pm ET | Individual PDF using the supplied template; main text at most 4 pages, excluding references/appendices. LEARN Dropbox only. No-late-penalty extension through Tue Dec 15, 11:59pm ET. |

Assignment 2 points: context 8, critique 20, proposed changes 12.

Proposal points: research question 3, prior work 3, novelty 3, impact 2, risks 2, resources 2, weekly plan 2, milestones 2, plus 1 for writing quality. The weekly plan should cover about eight weeks from the proposal to the final submission, including reading week.

The [final-project rubric](project/course-materials/final-project-2026-11-28/research-project-rubric.pdf) and [report template](project/course-materials/final-project-2026-11-28/final-report-template/README.md) now govern final submission: four pages of main text, excluding references and optional appendices, with the supplied font size, margins, and spacing. The report is graded on clarity (15 marks) and technical contribution (20); the recorded presentation is worth 10 marks. See the [requirements summary](project/course-materials/final-project-2026-11-28/README.md) for required sections, the grading breakdown, supporting materials, and AI-use disclosure.

## Required in-person days

Class is in person and is not recorded: Fridays, 1:00–3:50pm, PSE 4053.

These are the dates a graded component requires you to be there:

| Date | Why you have to be there |
| --- | --- |
| Your presentation Friday | Group paper presentation. Show up on time, ready to present. The day comes from the sign-up sheet, which was not in this export. Student-led sessions run in Weeks 3–10, and each student presents once. |
| Fri Oct 23 | Midterm exam, in class. |

The individual research-project presentation is a recorded video submitted online; the new rubric does not require an in-person project presentation.

Every other Friday in the table below is a regular class meeting. The materials do not describe a separate attendance grade for those days. Guest lectures were still listed as “Week ??”.

Week numbers below follow the slides: Week 5 is the October 9 proposal, and Week 6 is the October 23 midterm, so reading week is not counted as a course week. Friday dates use the UW Fall 2026 calendar (classes begin September 9, classes end December 8, reading week October 10–18). Weeks 7–12 are expected from that numbering; only October 23 is printed as a calendar date for an in-class assessment.

| Week | Date | In class |
| --- | --- | --- |
| 1 | Fri Sep 11 | Prof lecture (L01) and discussion |
| 2 | Fri Sep 18 | Prof lecture (L02) |
| 3 | Fri Sep 25 | Prof lecture (L03), then student paper sessions begin |
| 4 | Fri Oct 2 | Prof lecture (L04) and student paper sessions |
| 5 | Fri Oct 9 | Prof lecture and student paper sessions |
| — | Fri Oct 16 | No class. Reading week. |
| 6 | Fri Oct 23 | Midterm exam. No prof lecture. |
| 7 | Fri Oct 30 | Expected: prof lecture and student paper sessions |
| 8 | Fri Nov 6 | Expected: prof lecture and student paper sessions |
| 9 | Fri Nov 13 | Expected: prof lecture and student paper sessions |
| 10 | Fri Nov 20 | Expected: last week of student paper sessions |
| 11 | Fri Nov 27 | Expected class. Micro-survey is due this date. |
| 12 | Fri Dec 4 | Expected regular class. Final report and recorded presentation are due Tue Dec 8, with a no-penalty extension through Dec 15. |

## Repository

| Directory | Contents |
| --- | --- |
| [`assignments/`](assignments/) | Assignment handouts, starter zips, and write-ups (`a1/`, `a2/`) |
| [`lectures/`](lectures/) | Slides L01–L05, annotated copies of L01–L04, and summary PDFs; [LaTeX sources and build script](lectures/summaries/) |
| [`midterm/`](midterm/) | [Exam cover](midterm/midterm-cover.pdf), [reference sheet](midterm/reference-sheet.pdf), and [study guide](midterm/midterm-guide.pdf) |
| [`project/`](project/README.md) | Experiment harness, proposal, feasibility analysis, [research plan](project/research-plan.md), and [current final-project course materials](project/course-materials/final-project-2026-11-28/README.md) |

Lecture topics: L01 AI risks and taxonomies, L02 algorithmic fairness, L03 evaluation and auditing, L04 measurement and data curation, L05 data memorization and private learning.

## Lecture catch-up PDFs

Each lecture summary is two pages, aimed at readers with a machine-learning background. These AI-assisted notes reconstruct the slides and available annotations; discussion reasoning is inferred, not a transcript of classroom responses. The midterm guide separates confirmed exam information from study priorities and includes worked examples.

| Notes | PDF | LaTeX source |
| --- | --- | --- |
| L01: AI risks, harms, and the system around the model | [Read](lectures/L01-summary.pdf) | [Source](lectures/summaries/L01-summary.tex) |
| L02: Algorithmic fairness | [Read](lectures/L02-summary.pdf) | [Source](lectures/summaries/L02-summary.tex) |
| L03: Evaluation and auditing | [Read](lectures/L03-summary.pdf) | [Source](lectures/summaries/L03-summary.tex) |
| L04: Measurement and data curation | [Read](lectures/L04-summary.pdf) | [Source](lectures/summaries/L04-summary.tex) |
| L05: Memorization and private learning | [Read](lectures/L05-summary.pdf) | [Source](lectures/summaries/L05-summary.tex) |
| Midterm study guide | [Read](midterm/midterm-guide.pdf) | [Source](lectures/summaries/midterm-guide.tex) |

The PDFs live alongside the lecture slides or midterm documents. LaTeX sources and supporting files are in `lectures/summaries/`. To rebuild with Tectonic installed, run `sh lectures/summaries/build.sh`; it writes the PDFs to those locations. Each note's slide trail uses PDF page numbers rather than the decks' continuous printed numbering.
