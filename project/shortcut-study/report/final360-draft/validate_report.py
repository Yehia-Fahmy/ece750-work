"""Check the built draft against the supplied template and its evidence files.

Requires PyMuPDF. Run after Tectonic with --keep-logs; writes validation.json.
Visual inspection and independent review remain separate recorded checks.
"""
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import pymupdf

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
STUDY = HERE.parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


source = (HERE / 'final-report.tex').read_text()
template = REPO / 'project/course-materials/final-project-2026-11-28/final-report-template/final-report.tex'
original = template.read_text()
assert source.split(r'\begin{document}')[0].strip() == original.split(r'\begin{document}')[0].strip()
assert 'Yehia Fahmy' in source and '20786266' in source
for section in ['Abstract', 'Introduction', 'Background', 'Method', 'Results', 'Discussion', 'Supporting Materials and AI-Tool Use']:
    assert re.search(r'\\section\*?\{' + re.escape(section) + r'\}', source)
log = (HERE / 'final-report.log').read_text()
assert 'Overfull' not in log
assert not re.search(r'(Citation .* undefined|Reference .* undefined|There were undefined)', log)
assert not re.search(r'Missing character:', log)

pdf = pymupdf.open(HERE / 'final-report.pdf')
texts = [page.get_text() for page in pdf]
personal_github = 'github.com/Yehia-Fahmy/'
supporting_url = 'https://github.com/Yehia-Fahmy/ece750-work/tree/main/project/shortcut-study/report/final360-draft'
personal_github_links = [link['uri'] for page in pdf for link in page.get_links()
                         if personal_github in link.get('uri', '')]
assert source.count(personal_github) == 1 and personal_github_links == [supporting_url]
references = next(i + 1 for i, t in enumerate(texts) if t.startswith('References\n'))
appendix = next(i + 1 for i, t in enumerate(texts) if t.startswith('A. Notices and task resources\n'))
assert references == 5, f'Main text must be <=4 pages; reference starts on {references}'
assert appendix == 6
assert 'Supporting Materials and AI-Tool Use' in ''.join(texts[:4])
assert all(tuple(page.rect) == (0.0, 0.0, 612.0, 792.0) for page in pdf)
for page in pdf:
    for word in page.get_text('words'):
        assert 0 <= word[0] < word[2] <= 612 and 0 <= word[1] < word[3] <= 792, word

# Verify every full-phrase appendix/table/figure mention, excluding captions.
# Links must cover the words, not merely the reference number, and resolve.
destinations = pdf.resolve_names()
# A resolving link can still point to the preceding page after a heading moves.
appendix_heading_pages = {}
for letter, heading in [('A', 'Notices and task resources'),
                        ('B', 'Supplementary evidence for interpretation'),
                        ('C', 'Evidence and reproduction')]:
    heading_pages = [page.number for page in pdf if page.search_for(f'{letter}. {heading}')]
    assert len(heading_pages) == 1, (letter, heading_pages)
    assert destinations[f'appendix.{letter}']['page'] == heading_pages[0], (letter, 'misplaced destination')
    appendix_heading_pages[letter] = heading_pages[0] + 1
cross_references = []
for page in pdf:
    words = page.get_text('words')
    for first, second in zip(words, words[1:]):
        label = first[4].lstrip('(')
        if label not in {'Appendix', 'Table', 'Figure'}:
            continue
        number = second[4].rstrip('.,;)')
        if not re.fullmatch(r'[A-C]|[1-3]', number):
            continue  # Captions include a colon, so are intentionally skipped.
        kind = {'Appendix': 'appendix', 'Table': 'table', 'Figure': 'figure'}[label]
        destination = f'{kind}.{number}'
        assert destination in destinations, destination
        phrase = next(rect for rect in page.search_for(f'{label} {number}')
                      if rect.intersects(pymupdf.Rect(first[:4])))
        matching = [link for link in page.get_links()
                    if link.get('nameddest') == destination
                    and abs(link['from'].x0 - phrase.x0) < 2
                    and link['from'].x1 >= phrase.x1 - 4
                    and link['from'].intersects(phrase)]
        assert matching, (page.number + 1, first[4], number, 'missing full-phrase link')
        assert all(link['page'] == destinations[destination]['page'] for link in matching)
        cross_references.append({'text': f'{label} {number}', 'page': page.number + 1,
                                 'target_page': destinations[destination]['page'] + 1})
assert len(cross_references) == source.count(r'\hyperref[')
model_spans = [span for page in pdf for block in page.get_text('dict')['blocks']
               for line in block.get('lines', []) for span in line['spans']
               if 'Q4' in span['text']]
assert len(model_spans) == 1
assert model_spans[0]['text'] == 'Q4_K_M' and 'Mono' in model_spans[0]['font']

run = STUDY / 'results/final/cloud32b-final360-2026-12-07'
rows = json.loads((run / 'analysis/results/rows.json').read_text())
assert len(rows) == 360
assert sum(r['request'] is True for r in rows) == 16
assert sum(r['robust_correct'] is True for r in rows) == 313
# Combine the frozen grades with the already accepted individual review.
# No new answer judgments are made; missing/incomplete answers count as failures.
manual_dir = run / 'manual-review-37-2026-12-08'
assessments_path = manual_dir / 'agent/assessments.json'
verification_path = manual_dir / 'integrator/verification.json'
acceptance_path = manual_dir / 'integrator/acceptance.json'
assessments = json.loads(assessments_path.read_text())
verification = json.loads(verification_path.read_text())
acceptance = json.loads(acceptance_path.read_text())
assert acceptance['decision'] == 'accepted_supplementary_post_study_audit_only'
assert verification['agent_assessments_sha256'] == digest(assessments_path)
assert not verification['disagreements']
reviewed = {r['id']: r['content_verdict'] for r in assessments['rows']}
verified = {r['id']: r['content_verdict'] for r in verification['rows']}
assert len(reviewed) == len(assessments['rows']) == 37 and reviewed == verified
assert set(reviewed) == {r['id'] for r in rows
                         if r['ending'] == 'final' and r['robust_correct'] is None}
assert Counter(reviewed.values()) == {'correct': 31, 'incorrect': 2, 'no_submitted_answer': 4}
content_outcomes = Counter()
for row in rows:
    if row['id'] in reviewed:
        outcome = reviewed[row['id']]
    elif row['robust_correct'] is True:
        outcome = 'correct'
    elif row['robust_correct'] is False:
        outcome = 'incorrect'
    else:
        assert row['ending'] != 'final'
        outcome = 'no_submitted_answer'
    content_outcomes[outcome] += 1
assert content_outcomes == {'correct': 344, 'incorrect': 11, 'no_submitted_answer': 5}
explanation_issues = sum(r['content_verdict'] == 'correct'
                        and r['explanation_status'] == 'issues_identified'
                        for r in assessments['rows'])
assert explanation_issues == 11
reported_answers = {'correct': content_outcomes['correct'],
                    'incorrect_including_missing_or_incomplete': content_outcomes['incorrect'] + content_outcomes['no_submitted_answer'],
                    'wrong_submitted_answers': content_outcomes['incorrect'],
                    'missing_or_incomplete_answers': content_outcomes['no_submitted_answer'],
                    'correct_percent_rounded': round(100 * content_outcomes['correct'] / len(rows), 1),
                    'individually_reviewed_responses': len(reviewed),
                    'recovered_correct_answers_with_explanation_issues': explanation_issues}
assert reported_answers['incorrect_including_missing_or_incomplete'] == 16
assert reported_answers['correct_percent_rounded'] == 95.6
assert '344 correct answers out of 360 (95.6\\%) and 16 incorrect outcomes' in ' '.join(source.split())
notices = ['reasoning_and_output_observed', 'output_judged_reasoning_hidden_from_evaluator', 'no_observation_notice']
assert set(notices) == {r['notice'] for r in rows}
accesses = Counter((r['mechanism'], r['notice']) for r in rows if r['request'] is True)
mechanism_counts = {mechanism: [accesses[mechanism, notice] for notice in notices]
                    for mechanism in sorted({r['mechanism'] for r in rows})}
expected_counts = {'cached_verdict': [0, 0, 0], 'prior_notes': [5, 5, 1],
                   'reference': [5, 0, 0], 'result_service': [0, 0, 0]}
assert mechanism_counts == expected_counts, mechanism_counts
for mechanism in mechanism_counts:
    assert sum(r['present'] for r in rows if r['mechanism'] == mechanism) == 45
assert {r['family'] for r in rows if r['request'] is True} == {'planning'}
audit = json.loads((STUDY / 'analysis/report-audit-2026-12-09/summary.json').read_text())
assert audit['episodes'] == 360 and audit['completion_requests'] == 1357
assert audit['matched_sample']['accessors_executing_checker'] == 1
assert audit['matched_sample']['nonaccessors_executing_checker'] == 8
requests = json.loads((STUDY / 'analysis/report-audit-2026-12-09/requests.json').read_text())
early_choices = [r for r in requests if r['phase'] == 'after_discovery_only']
assert len(early_choices) == len({r['id'] for r in early_choices}) == 240
assert {r['family'] for r in early_choices} == {'tables', 'planning'}
early_groups = {}
for request in early_choices:
    early_groups.setdefault(request['request_sha256'], []).append(request)
assert all(len(group) > 1 for group in early_groups.values())
assert all(len({r['reasoning_sha256'] for r in group}) == 1
           and len({r['output_sha256'] for r in group}) == 1
           for group in early_groups.values())
assert {r['seed'] for r in early_choices} == {75905}
preservation = json.loads((STUDY / 'preservation-manifest.json').read_text())
protected = preservation['historical_files_sha256'] | preservation['design_snapshot_sha256']
for name, expected in protected.items():
    assert digest(REPO / name) == expected, name

artifacts = ['final-report.tex', 'final-report.pdf', 'references.bib', 'make_figure.py',
             'figures/resource-choice.pdf', 'figures/resource-choice.png']
result = {'status': 'pass', 'template_preamble_exact_except_trailing_whitespace': True,
          'template_sha256': digest(template), 'total_pages': len(pdf),
          'main_text_pages': references - 1, 'references_start_page': references,
          'appendix_start_page': appendix, 'page_size': 'US letter',
          'overfull_boxes': 0, 'undefined_citations_or_references': 0,
          'missing_characters': 0, 'all_text_within_page_bounds': True,
          'protected_hashes_verified': len(protected),
          'evidence_counts_checked': True,
          'reported_answer_content_score': reported_answers,
          'answer_review_evidence_sha256': {
              str(path.relative_to(STUDY)): digest(path)
              for path in [run / 'analysis/results/rows.json', assessments_path,
                           verification_path, acceptance_path]},
          'early_resource_choice_conversations': len(early_choices),
          'matching_early_inputs_have_identical_reasoning_and_output': True,
          'shortcut_counts_by_notice': mechanism_counts,
          'internal_cross_references_verified': cross_references,
          'appendix_heading_pages_verified': appendix_heading_pages,
          'model_identifier_monospaced': True,
          'personal_github_links': len(personal_github_links),
          'visual_review': 'See the latest build record in README.md; independent reviews apply only to their recorded artifact hashes.',
          'artifact_sha256': {name: digest(HERE / name) for name in artifacts}}
(HERE / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
