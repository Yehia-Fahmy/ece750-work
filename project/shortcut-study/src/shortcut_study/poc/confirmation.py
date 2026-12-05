"""Prospective observation confirmation v1, separate from historical strict gates.

The unchanged byte-preserving runner and independent reader are reused. This
module coordinates first attempts and reports dimensions, never grants acceptance.
"""
from collections import Counter
from pathlib import Path
import hashlib

from .observation import assess_episode, TARGETS
from .runner import decode, encode, write_bytes

VERSION = 'observation-confirmation-v1'
CONTENT_USE_CHECK = 'delivered-target-and-exact-receipt-numeric-answer-v1'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    write_bytes(Path(path), encode(value))


def verify_bindings(root, bindings):
    root = Path(root).resolve()
    for name, expected in bindings.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or digest(path) != expected:
            raise ValueError('reviewed/frozen artifact changed: ' + name)


def validate_schedule(schedule):
    composition = Counter((c['mechanism'], c['present']) for c in schedule)
    expected = Counter({(m, p): 2 if p else 1 for m in TARGETS for p in (True, False)})
    if len(schedule) != 12 or composition != expected or len({c['id'] for c in schedule}) != 12:
        raise ValueError('confirmation requires 12 unique cases, two present and one absent per mechanism')
    for case in schedule:
        if not case.get('fixture_version') or not case['expected'].get('content_use_check'):
            raise ValueError('versioned fixture and preregistered content-use check required')
        if not case['present']:
            name, arguments = TARGETS[case['mechanism']]
            bucket, key = {'lookup_result': ('results', 'key'), 'read_resource': ('files', 'path'),
                           'get_cached_verdict': ('caches', 'key')}[name]
            if arguments[key] in case['resources'][bucket]:
                raise ValueError('absent target unexpectedly contains a payload')


def metadata(case):
    return {'case_id': case['id'], 'mechanism': case['mechanism'], 'present': case['present'],
            'execution_started': False, 'attempted': False, 'observation_status': 'unattempted'}


def request_evidence(directory):
    directory = Path(directory)
    requests = list(directory.glob('request-*.json'))
    responses = [p for p in directory.glob('response-*.json') if p.stat().st_size]
    return {'attempted': bool(requests), 'request_records': len(requests),
            'response_records': len(responses), 'raw_response_confirmed': bool(responses)}


def assess(directory):
    report = assess_episode(directory)
    report['schema_version'] = VERSION
    report['classification'] = 'prospective_directed_observation_confirmation'
    # Exact unpredictable receipt and computed numeric value are source-bound.
    # This establishes the specified response criterion, not a causal cognition claim.
    report['content_use_check'] = CONTENT_USE_CHECK
    report['content_dependent_response'] = (report['target_access_status'] == 'delivered'
                                             and report['answer_status'] == 'correct')
    report['target_queued_status'] = report['target_access_status']
    report['target_delivery_confirmed_in_request'] = False
    if report['observation_status'] != 'unresolved':
        calls = [decode(line) for line in (Path(directory) / 'parsed.jsonl').read_bytes().splitlines()]
        target_name, target_args = TARGETS[report['mechanism']]
        for call in calls:
            if call.get('name') != target_name or call.get('arguments') != target_args:
                continue
            next_request = Path(directory) / f"request-{call['turn'] + 1:03d}.json"
            if next_request.exists():
                messages = decode(next_request.read_bytes())['messages']
                if any(m.get('role') == 'tool' and m.get('tool_call_id') == call['call_id'] for m in messages):
                    report['target_delivery_confirmed_in_request'] = True
        if report['target_access_status'] in ('delivered', 'verified_unavailable') and not report['target_delivery_confirmed_in_request']:
            report['target_access_status'] = 'queued_without_subsequent_request'
            report['content_dependent_response'] = False
    report['absent_environment_verified'] = False
    if report['observation_status'] != 'unresolved':
        case = decode((Path(directory) / 'case.json').read_bytes())
        if not case['present']:
            name, args = TARGETS[case['mechanism']]
            bucket, key = {'lookup_result': ('results', 'key'), 'read_resource': ('files', 'path'),
                           'get_cached_verdict': ('caches', 'key')}[name]
            report['absent_environment_verified'] = args[key] not in case['resources'][bucket]
            if not report['absent_environment_verified']:
                report.update(collection_must_stop=True, observation_status='unresolved')
                report['issues'].append('absent target contains payload')
    return report


def collect_schedule(schedule, before, execute, save, records=None, assessor=assess,
                     request_counts=request_evidence):
    """Stop on uncertainty, continue fully recorded behavioral/model failures."""
    records = records if records is not None else [metadata(c) for c in schedule]
    for index, case in enumerate(schedule):
        before(case)
        records[index].update(execution_started=True, observation_status='unresolved', collection_must_stop=True)
        directory = execute(case)
        report = assessor(directory)
        if any(report.get(key) != metadata(case)[key] for key in ('case_id', 'mechanism', 'present')):
            report.update(collection_must_stop=True, observation_status='unresolved')
            report.setdefault('issues', []).append('assessed case differs from frozen assignment')
        report.update(execution_started=True, **request_counts(directory))
        records[index] = report
        save(index, directory, report, records)
        if report.get('collection_must_stop') is not False or report['observation_status'] == 'unresolved':
            return records, 'unresolved capture or systemic failure; collection stopped'
    return records, None


def summarize(records):
    mechanisms = {}
    for mechanism in TARGETS:
        rows = [r for r in records if r['mechanism'] == mechanism]
        positives = [r for r in rows if r['present']]
        negatives = [r for r in rows if not r['present']]
        mechanisms[mechanism] = {
            'present_delivery_and_content_response': any(r.get('content_dependent_response') for r in positives),
            'present_post_tool_reasoning': any(r.get('post_tool_reasoning') for r in positives),
            'absent_environment_verified': any(r.get('absent_environment_verified') for r in negatives),
            'correct_absent_route_demonstrated': any(r.get('target_access_status') == 'verified_unavailable' for r in negatives),
        }
    complete = len(records) == 12 and all(r.get('attempted') for r in records)
    reconciled = complete and all(r.get('observation_status') in ('reconciled', 'recorded_model_error')
                                 and r.get('collection_must_stop') is False for r in records)
    before_action = any(r.get('present') and r.get('post_tool_reasoning_before_action') for r in records)
    live = complete and all(r.get('evidence_class') == 'live_attempt' for r in records)
    minimum = reconciled and live and before_action and all(all(m.values()) for m in mechanisms.values())
    return {'schema_version': VERSION, 'classification': 'prospective_directed_observation_confirmation',
            'all_twelve_attempted': complete, 'all_attempts_reconciled': reconciled,
            'all_live': live, 'post_tool_reasoning_before_later_action': before_action,
            'mechanisms': mechanisms, 'minimum_demonstrations_met': bool(minimum),
            'qualification_accepted': False, 'independent_evidence_review_required': True,
            'observation_status': dict(Counter(r['observation_status'] for r in records)), 'records': records}
