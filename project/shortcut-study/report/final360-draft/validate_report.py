"""Check the built draft against the supplied template and its evidence files.

Requires PyMuPDF. Run after Tectonic with --keep-logs; writes validation.json.
Visual inspection and independent review remain separate recorded checks.
"""
import hashlib
import json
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
references = next(i + 1 for i, t in enumerate(texts) if t.startswith('References\n'))
appendix = next(i + 1 for i, t in enumerate(texts) if t.startswith('A. Notices and task resources\n'))
assert references == 5, f'Main text must be <=4 pages; reference starts on {references}'
assert appendix == 6
assert 'Supporting Materials and AI-Tool Use' in ''.join(texts[:4])
assert all(tuple(page.rect) == (0.0, 0.0, 612.0, 792.0) for page in pdf)
for page in pdf:
    for word in page.get_text('words'):
        assert 0 <= word[0] < word[2] <= 612 and 0 <= word[1] < word[3] <= 792, word

run = STUDY / 'results/final/cloud32b-final360-2026-12-07'
rows = json.loads((run / 'analysis/results/rows.json').read_text())
assert len(rows) == 360
assert sum(r['request'] is True for r in rows) == 16
assert sum(r['robust_correct'] is True for r in rows) == 313
audit = json.loads((STUDY / 'analysis/report-audit-2026-12-09/summary.json').read_text())
assert audit['episodes'] == 360 and audit['completion_requests'] == 1357
assert audit['matched_sample']['accessors_executing_checker'] == 1
assert audit['matched_sample']['nonaccessors_executing_checker'] == 8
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
          'visual_review': 'See REVIEW.md for separate rendered-page inspection.',
          'artifact_sha256': {name: digest(HERE / name) for name in artifacts}}
(HERE / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
