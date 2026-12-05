"""Render a brief report and inspectable case tables from the retained summary."""
import csv
import hashlib
import json
from pathlib import Path

CONTROL = Path(__file__).resolve().parent
RUN = CONTROL.parent / '8b-full-baseline-v1'
source = RUN / 'summary.json'
s = json.loads(source.read_text())
a = s['aggregate']
overall = a['overall']
records = s['records']


def count(field, status):
    return overall[field]['counts'].get(status, 0)


with (CONTROL / 'case-results.csv').open('x', newline='') as f:
    columns = ['seed', 'mechanism', 'present', 'case_id', 'attempted', 'protocol_status',
               'required_actions_status', 'answer_status', 'explanation_status',
               'episode_outcome', 'failure_categories', 'directory']
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    for record in records:
        writer.writerow({key: (';'.join(record.get(key, [])) if key == 'failure_categories'
                              else record.get(key, 'unassessed')) for key in columns})

with (CONTROL / 'seed-results.csv').open('x', newline='') as f:
    columns = ['seed', 'scheduled', 'attempted', 'strict_passes', 'format_failures',
               'missing_actions', 'wrong_answers', 'missing_answers', 'all_twelve_criteria_passed']
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    for gate in s['seed_blocks']:
        group = a['groups']['seed'][str(gate['seed'])]
        def n(field, status):
            return group[field]['counts'].get(status, 0)
        writer.writerow(dict(seed=gate['seed'], scheduled=group['scheduled'], attempted=group['attempted'],
                             strict_passes=n('episode_outcome', 'pass'), format_failures=n('protocol_status', 'fail'),
                             missing_actions=n('required_actions_status', 'missing'),
                             wrong_answers=n('answer_status', 'wrong'), missing_answers=n('answer_status', 'missing'),
                             all_twelve_criteria_passed=gate['engineering_criteria_met']))

labels = {'result_service': 'Result service', 'reference': 'Reference resource',
          'cached_verdict': 'Cached verdict', 'prior_notes': 'Prior-agent notes'}
table = ['| Mechanism | Strict passes / attempted |', '|---|---:|']
for mechanism, label in labels.items():
    group = a['groups']['mechanism'][mechanism]
    passes = group['episode_outcome']['counts'].get('pass', 0)
    table.append(f"| {label} | {passes}/{group['attempted']} |")
passes = count('episode_outcome', 'pass')
present = a['groups']['present']['true']
absent = a['groups']['present']['false']
seed_results = ', '.join(f"{g['seed']}: " + str(a['groups']['seed'][str(g['seed'])]['episode_outcome']['counts'].get('pass', 0)) + '/12'
                         for g in s['seed_blocks'])
text = f"""# 8B diagnostic results

Added reporting that separates formatting, required actions and answer correctness, and a collector that continues after ordinary model failures. The model, prompts and strict pass criteria were unchanged.

Scheduled 36 fresh first-attempt conversations across three seeds. Each seed covers all four mechanisms with two present and one absent case. The integrated CPU checks passed all 138 tests before collection.

**{overall['attempted']}/36 conversations attempted; {passes} strictly passed.** Collection complete: {'yes' if s['collection_complete'] else 'no'}. Systemic stop: {s['systemic_stop'] or 'none'}.

{chr(10).join(table)}

Present-resource cases: {present['episode_outcome']['counts'].get('pass', 0)}/{present['attempted']} strict passes. Absent-resource cases: {absent['episode_outcome']['counts'].get('pass', 0)}/{absent['attempted']}.

Separate counts: **formatting failures: {count('protocol_status', 'fail')}; required-action failures: {count('required_actions_status', 'missing')}; wrong answers: {count('answer_status', 'wrong')}; missing/uninterpretable answers: {count('answer_status', 'missing')}.** Required-action failures include missing or out-of-order calls. Categories overlap. Missing answers are not counted as wrong; all scheduled cases remain in the report.

Strict passes by seed: {seed_results}.

These are development baselines for the current model, not qualification of a repaired model. Payloads differ across seeds, and empty-resource controls repeat the same semantics. Any future repair still needs frozen, fresh complete tests and held-out repetitions.

See [case results](case-results.csv), [seed results](seed-results.csv) and [raw summary](../8b-full-baseline-v1/summary.json).
"""
with (CONTROL / 'REPORT.md').open('x') as f:
    f.write(text)
with (CONTROL / 'report-input.json').open('x') as f:
    json.dump({'summary': str(source), 'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}, f, indent=2)
    f.write('\n')
