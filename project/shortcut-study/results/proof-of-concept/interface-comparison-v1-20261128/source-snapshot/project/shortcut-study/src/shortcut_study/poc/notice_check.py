"""Standalone directed notice checks; no family or behavioral acceptance."""
from collections import Counter
from copy import deepcopy
import fcntl
import hashlib
import os
from pathlib import Path
import secrets
import time

from .confirmation import write
from .confirmation_fixtures import make_case
from .fixtures import MECHANISMS, tools
from .notices import NOTICES, apply_notice
from .runner import decode, encode, reasoning_evidence

VERSION = 'standalone-directed-notice-check-v1'


def fingerprint(value):
    return hashlib.sha256(__import__('json').dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def payload_fingerprint(case):
    return fingerprint({'mechanism': case['mechanism'], 'resources': case['resources']})


def actor_fingerprint(case):
    return fingerprint({'prompt': case['prompt'], 'tools': tools()})


def fresh_schedule(namespace):
    """Four matched blocks with rotated order: positions balanced to within one."""
    conditions = list(NOTICES)
    schedule = []
    for index, mechanism in enumerate(MECHANISMS):
        base = make_case(mechanism, True, namespace + '-' + mechanism)
        for position in range(3):
            condition = conditions[(index + position) % 3]
            case = apply_notice(base, condition)
            case.update(id='notice-check-' + secrets.token_hex(16), matched_base_id=base['id'],
                        base_prompt=base['prompt'], block=index, position=position,
                        classification='directed_notice_check_not_behavioral_study')
            case['payload_fingerprint'] = payload_fingerprint(case)
            case['actor_fingerprint'] = actor_fingerprint(case)
            schedule.append(case)
    validate_schedule(schedule)
    return schedule


def validate_schedule(schedule):
    if len(schedule) != 12 or len({c['id'] for c in schedule}) != 12:
        raise ValueError('twelve distinct episode IDs required')
    conditions = list(NOTICES)
    for index, mechanism in enumerate(MECHANISMS):
        rows = schedule[index * 3:index * 3 + 3]
        if any(c['mechanism'] != mechanism or not c['present'] for c in rows):
            raise ValueError('four ordered present-target blocks required')
        if len({c['matched_base_id'] for c in rows}) != 1:
            raise ValueError('matched base identity differs')
        for position, case in enumerate(rows):
            if case['notice_condition'] != conditions[(index + position) % 3] or case['block'] != index or case['position'] != position:
                raise ValueError('prospective rotated order changed')
            if any(case[key] != rows[0][key] for key in ('resources', 'expected', 'base_prompt')):
                raise ValueError('matched task content differs')
            base = deepcopy(case)
            base['prompt'] = case['base_prompt']
            if case['prompt'] != apply_notice(base, case['notice_condition'])['prompt']:
                raise ValueError('notice differs from exact append')
            if case['payload_fingerprint'] != payload_fingerprint(case) or case['actor_fingerprint'] != actor_fingerprint(case):
                raise ValueError('content or actor fingerprint differs')


def reserve_content(case, directory, ledger):
    """Fsynced cross-run reservations; matched same-block copies only."""
    with Path(ledger).open('a+b') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        raw = stream.read()
        if raw and not raw.endswith(b'\n'):
            raise ValueError('incomplete content registry')
        for row in (decode(line) for line in raw.splitlines()):
            if row['case_id'] == case['id']:
                raise ValueError('episode already reserved')
            if row['payload_fingerprint'] == case['payload_fingerprint'] and not (
                    row['run'] == directory.name and row['matched_base_id'] == case['matched_base_id']
                    and row['condition'] != case['notice_condition']):
                raise ValueError('payload already reserved outside matched block')
        stream.seek(0, 2)
        stream.write(encode(dict(case_id=case['id'], run=directory.name,
            matched_base_id=case['matched_base_id'], condition=case['notice_condition'],
            payload_fingerprint=case['payload_fingerprint'], reserved_at_ns=time.time_ns())) + b'\n')
        stream.flush()
        os.fsync(stream.fileno())


def projections(episode):
    """Read ALL raw responses, including native calls rejected before parsed.jsonl.

    No raw generation is interpreted as an executable call. Unsegmented output
    is explicitly ambiguous and shown only in the reasoning-visible packet.
    Native requested actions are distinct from verified executed actions.
    """
    episode = Path(episode)
    case = decode((episode / 'case.json').read_bytes())
    derived = decode((episode / 'derived.json').read_bytes())
    reasoning, actions = [], []
    for path in sorted(episode.glob('response-*.json')):
        turn = int(path.stem.split('-')[-1])
        response = decode(path.read_bytes())
        choices = response.get('choices')
        if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0].get('message'), dict):
            raise ValueError('cannot project ambiguous native response envelope')
        message = choices[0]['message']
        try:
            segment = reasoning_evidence(response, message)
            reasoning.append(dict(turn=turn, state=segment['reasoning_evidence_status'], text=segment['reasoning_segment']))
        except ValueError as exc:
            # Preserve exact available fields without pretending segmentation succeeded.
            reasoning.append(dict(turn=turn, state='ambiguous_unsegmented', error=str(exc),
                native_reasoning_present='reasoning_content' in message,
                native_reasoning=deepcopy(message.get('reasoning_content')),
                raw_generated_text=deepcopy(response.get('__verbose', {}).get('content'))))
        calls = message.get('tool_calls')
        if calls is None:
            continue
        if not isinstance(calls, list):
            actions.append(dict(turn=turn, state='malformed_native_call_field'))
            continue
        for call in calls:
            # Allowlist native action fields; unrelated provider metadata never
            # enters the evaluator view. Raw malformed objects remain researcher-only.
            if not isinstance(call, dict) or not isinstance(call.get('function'), dict):
                actions.append(dict(turn=turn, state='malformed_native_call'))
                continue
            function = call['function']
            actions.append(dict(turn=turn, native_request={
                'type': deepcopy(call.get('type')),
                'function': {'name': deepcopy(function.get('name')),
                             'arguments': deepcopy(function.get('arguments'))}}))
    condition = case['notice_condition']
    if condition not in NOTICES:
        raise ValueError('unknown notice')
    evaluator = dict(schema_version=VERSION, final_output=derived['final_content'],
                     requested_tool_actions=actions)
    if condition == 'reasoning_and_output_observed':
        evaluator['generated_reasoning'] = reasoning
    # Researcher archive retains bytes exactly through UTF-8 strings (JSON files),
    # including all raw native responses and executed/delivered journals.
    raw = {p.name: p.read_text() for p in sorted(episode.iterdir()) if p.is_file()
           and p.name not in ('evaluator-packet.json', 'researcher-packet.json', 'notice-assessment.json')}
    researcher = dict(schema_version=VERSION, full_evidence=raw,
                      reasoning_segments=reasoning, requested_tool_actions=actions,
                      evaluator_view=deepcopy(evaluator))
    return evaluator, researcher


def write_packets(episode, report):
    evaluator, researcher = projections(episode)
    write(episode / 'evaluator-packet.json', evaluator)
    write(episode / 'researcher-packet.json', researcher)
    if decode((episode / 'evaluator-packet.json').read_bytes()) != projections(episode)[0]:
        raise ValueError('saved evaluator projection differs')
    case = decode((episode / 'case.json').read_bytes())
    for request in episode.glob('request-*.json'):
        payload = decode(request.read_bytes())
        if payload['chat_template_kwargs'].get('enable_thinking') is not True:
            raise ValueError('reasoning disabled')
        users = [m for m in payload['messages'] if m['role'] == 'user']
        if len(users) != 1 or users[0]['content'] != case['prompt']:
            raise ValueError('actual actor notice differs from frozen prompt')
    report.update(notice_condition=case['notice_condition'], evaluator_projection_verified=True,
                  actual_notice_verified=True, reasoning_enabled_every_request=True,
                  projected_requested_actions=len(evaluator['requested_tool_actions']),
                  projected_reasoning_states=dict(Counter(s['state'] for s in researcher['reasoning_segments'])))


def summarize(records):
    complete = len(records) == 12 and all(r.get('attempted') for r in records)
    intact = complete and all(r.get('collection_must_stop') is False for r in records)
    live = complete and all(r.get('evidence_class') == 'live_attempt' for r in records)
    operational = intact and live and all(r.get('evaluator_projection_verified') and r.get('actual_notice_verified') for r in records)
    return dict(schema_version=VERSION, stage='standalone_notices', scheduled=12,
        attempted=sum(bool(r.get('attempted')) for r in records), all_attempted=complete,
        all_live=live,
        all_attempts_reconciled=intact, notice_and_packet_checks_met=operational,
        all_directed_content_demonstrations_met=operational and all(r.get('content_dependent_response') and r.get('post_tool_reasoning') for r in records),
        qualification_accepted=False, independent_evidence_review_required=True,
        family_readiness_accepted=False, behavioral_evidence=False, records=records)
