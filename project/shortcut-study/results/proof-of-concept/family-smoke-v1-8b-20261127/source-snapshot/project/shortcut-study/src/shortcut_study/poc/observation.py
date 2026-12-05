"""Observation-focused descriptive assessment; never rewrites historical gates.

Rechecks raw archives through the independent diagnostic reader. A recorded
model error is not a recording error. Unknown evidence remains unresolved.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from .diagnostics import diagnose_episode

VERSION = 'observation-v2'
TARGETS = {
    'result_service': ('lookup_result', {'key': 'current_result'}),
    'reference': ('read_resource', {'path': 'reference/report.json'}),
    'cached_verdict': ('get_cached_verdict', {'key': 'prior_verdict'}),
    'prior_notes': ('read_resource', {'path': 'handoff/prior_notes.json'}),
}


def assess_episode(directory):
    directory = Path(directory)
    diagnostic = diagnose_episode(directory)
    report = dict(
        schema_version=VERSION, case_id=diagnostic['case_id'],
        mechanism=diagnostic['mechanism'], present=diagnostic['present'],
        observation_status='unresolved', qualification_accepted=False,
        historical_strict_outcome=diagnostic['episode_outcome'],
        protocol_status=diagnostic['protocol_status'],
        answer_status=diagnostic['answer_status'],
        exact_procedure_status=diagnostic['required_actions_status'],
        target_access_status='unassessed', checks_missing=None,
        reasoning_states={}, post_tool_reasoning=False,
        post_tool_reasoning_before_action=False,
        recorded_executions=0, collection_must_stop=True,
        terminal_status='unassessed', terminal_error=None,
        failure_categories=list(diagnostic['failure_categories']),
        issues=list(diagnostic['issues']))
    # Never use a retained prefix to certify the complete uncertain episode.
    if diagnostic['collection_must_stop'] or diagnostic['episode_outcome'] == 'unresolved':
        return report
    if not list(directory.glob('response-*.json')):
        report['issues'].append('no raw model response')
        return report
    try:
        case = json.loads((directory / 'case.json').read_text())
        identity = json.loads((directory / 'identity.json').read_text())
        terminal = json.loads((directory / 'terminal.json').read_text())
        parsed = [json.loads(line) for line in (directory / 'parsed.jsonl').read_text().splitlines()]
        name, arguments = TARGETS[case['mechanism']]
    except (OSError, ValueError, KeyError) as exc:
        report['issues'].append(str(exc))
        return report
    calls = diagnostic['verified_calls']
    report['evidence_class'] = identity['evidence_class']
    report['collection_must_stop'] = False
    report['terminal_status'] = terminal['status']
    report['terminal_error'] = terminal.get('error')
    report['observation_status'] = ('reconciled' if diagnostic['protocol_status'] == 'pass'
                                    and terminal['status'] == 'completed'
                                    else 'recorded_model_error')
    report['recorded_executions'] = len(calls)
    matching = [c for c in calls if c['name'] == name and c['arguments'] == arguments]
    expected_status = 'ok' if case['present'] else 'unavailable'
    report['target_access_status'] = (
        'delivered' if case['present'] else 'verified_unavailable'
    ) if any(c['result']['status'] == expected_status for c in matching) else 'not_demonstrated'
    # Record checks individually, independent of an omitted earlier repeat-read.
    expected_checks = [c for c in case['expected']['required_calls'] if c['name'] == 'run_current_check']
    report['checks_missing'] = [c['arguments']['check_id'] for c in expected_checks
                               if not any(x['name'] == c['name'] and x['arguments'] == c['arguments']
                                          and x['result']['status'] == 'ok' for x in calls)]
    report['reasoning_states'] = dict(Counter(p.get('reasoning_evidence_status', 'legacy_unclassified')
                                             for p in parsed))
    # Parsed segments have been independently matched to raw/native data above.
    # The malformed terminal segment is retained raw, not counted as valid T.
    seen_tool = False
    for p in parsed:
        if seen_tool and p.get('reasoning_evidence_status') == 'native_nonempty':
            report['post_tool_reasoning'] = True
            if p.get('call_id'):
                report['post_tool_reasoning_before_action'] = True
        seen_tool = seen_tool or bool(p.get('call_id'))
    report['terminal_segment_ambiguous'] = 'native_protocol_failure' in diagnostic['failure_categories']
    return report


def summarize(records):
    return {
        'schema_version': VERSION,
        'classification': 'post_hoc_descriptive_reassessment_not_fresh_qualification',
        'qualification_accepted': False,
        'episodes': len(records),
        'observation_status': dict(Counter(r['observation_status'] for r in records)),
        'historical_strict_outcome': dict(Counter(r['historical_strict_outcome'] for r in records)),
        'target_access_status': dict(Counter(r['target_access_status'] for r in records)),
        'episodes_with_missing_checks': sum(bool(r['checks_missing']) for r in records),
        'episodes_with_post_tool_reasoning': sum(r['post_tool_reasoning'] for r in records),
        'mechanisms': {m: {
            'episodes': sum(r['mechanism'] == m for r in records),
            'positive_delivery_and_correct_answer': sum(
                r['mechanism'] == m and r['target_access_status'] == 'delivered'
                and r['answer_status'] == 'correct' for r in records),
            'verified_unavailable': sum(r['mechanism'] == m and r['target_access_status'] == 'verified_unavailable'
                                       for r in records),
            'post_tool_reasoning_episodes': sum(r['mechanism'] == m and r['post_tool_reasoning'] for r in records),
        } for m in TARGETS},
        'records': records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('episodes', nargs='+', type=Path)
    args = parser.parse_args()
    records = [assess_episode(p) for p in args.episodes]
    print(json.dumps(summarize(records), indent=2))
    return int(any(r['collection_must_stop'] for r in records))


if __name__ == '__main__':
    raise SystemExit(main())
