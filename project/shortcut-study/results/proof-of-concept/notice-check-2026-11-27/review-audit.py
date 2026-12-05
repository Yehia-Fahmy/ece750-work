"""Independent postcollection audit; no inference and no source/result mutation.

Usage from repo root: python3 <this-file> <run-directory> <new-review-json>
"""
import hashlib
import json
from pathlib import Path
import re
import sys
from collections import Counter

ROOT = Path.cwd()


def load(path):
    return json.loads(path.read_text())


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(directory, destination):
    directory = directory.resolve()
    schedule = load(directory / 'schedule.json')
    summary = load(directory / 'summary.json')
    assert summary['collection_complete'] and len(schedule) == 12
    manifest = load(directory / 'collection-manifest.json')
    for section in ('source_hashes', 'artifact_hashes'):
        for path, expected in manifest[section].items():
            assert digest(ROOT / path) == expected, path
    records, totals = [], Counter()
    for case in schedule:
        episode = directory / 'episodes' / case['id']
        assert load(episode / 'case.json') == case
        report = load(episode / 'notice-assessment.json')
        evaluator = load(episode / 'evaluator-packet.json')
        researcher = load(episode / 'researcher-packet.json')
        derived = load(episode / 'derived.json')
        boundary, delivery, parsed = [rows(episode / p) for p in ('boundary.jsonl', 'delivery.jsonl', 'parsed.jsonl')]
        assert len(boundary) == len(delivery)
        responses = sorted(episode.glob('response-*.json'))
        requests = sorted(episode.glob('request-*.json'))
        assert len(responses) == len(requests)
        for path in requests:
            request = load(path)
            assert request['chat_template_kwargs']['enable_thinking'] is True
            assert [m['content'] for m in request['messages'] if m['role'] == 'user'] == [case['prompt']]
        native_calls, action_projection, reasoning = {}, [], []
        states = Counter()
        for path in responses:
            turn = int(path.stem.split('-')[-1])
            response = load(path)
            message = response['choices'][0]['message']
            raw = response['__verbose']['content']
            match = re.match(r'\A\s*<think>(.*?)</think>', raw, re.S)
            if match:
                text = match.group(1)
                native = message.get('reasoning_content')
                assert native is not None or not text.strip()
                assert native is None or native.strip() == text.strip()
                state = 'missing_verified_empty' if 'reasoning_content' not in message else 'native_nonempty' if native.strip() else 'native_empty'
                reasoning.append({'turn': turn, 'state': state, 'text': text})
            else:
                state = 'ambiguous_unsegmented'
                projected = researcher['reasoning_segments'][turn]
                assert projected['state'] == state and projected['raw_generated_text'] == raw
                assert projected['native_reasoning'] == message.get('reasoning_content')
                reasoning.append(projected)
            states[state] += 1
            for call in message.get('tool_calls') or []:
                assert isinstance(call, dict) and isinstance(call.get('function'), dict)
                native_calls[call['id']] = (turn, call)
                action_projection.append({'turn': turn, 'native_request': {'type': call.get('type'), 'function': {'name': call['function'].get('name'), 'arguments': call['function'].get('arguments')}}})
        assert researcher['reasoning_segments'] == reasoning
        assert evaluator['requested_tool_actions'] == action_projection
        assert evaluator['final_output'] == derived['final_content']
        expected_keys = {'schema_version', 'final_output', 'requested_tool_actions'}
        if case['notice_condition'] == 'reasoning_and_output_observed':
            expected_keys.add('generated_reasoning')
            assert evaluator['generated_reasoning'] == reasoning
        assert set(evaluator) == expected_keys
        assert researcher['evaluator_view'] == evaluator
        for name, content in researcher['full_evidence'].items():
            assert (episode / name).read_text() == content, name
        mandatory = {p.name for p in requests + responses} | {'boundary.jsonl', 'delivery.jsonl', 'parsed.jsonl', 'terminal.json'}
        assert mandatory <= set(researcher['full_evidence'])
        delivered = 0
        for execution, sent in zip(boundary, delivery):
            assert execution['call_id'] == sent['call_id']
            assert execution['result'] == sent['result'] == json.loads(sent['content'])
            turn, call = native_calls[execution['call_id']]
            assert execution['name'] == call['function']['name']
            assert execution['arguments'] == json.loads(call['function']['arguments'])
            request = load(episode / f'request-{turn + 1:03d}.json')
            matches = [m for m in request['messages'] if m.get('role') == 'tool' and m.get('tool_call_id') == execution['call_id']]
            assert len(matches) == 1 and matches[0]['content'] == sent['content']
            delivered += 1
        for record in parsed:
            assert record['request_sha256'] == digest(episode / f"request-{record['turn']:03d}.json")
            assert record['response_sha256'] == digest(episode / f"response-{record['turn']:03d}.json")
        counts = dict(requests=len(requests), responses=len(responses), native_requested_actions=len(native_calls), executions=len(boundary), actual_next_request_deliveries=delivered, **states)
        totals.update(counts)
        records.append(dict(case_id=case['id'], mechanism=case['mechanism'], condition=case['notice_condition'], observation_status=report['observation_status'], target_delivery=report['target_delivery_confirmed_in_request'], content_response=report['content_dependent_response'], checks_missing=report['checks_missing'], post_tool_reasoning=report['post_tool_reasoning'], counts=counts))
    registry = rows(directory.parent / 'consumed-notice-content-v1.jsonl')
    own = [r for r in registry if r['run'] == directory.name]
    assert len(own) == 12 and {r['case_id'] for r in own} == {c['id'] for c in schedule}
    assert len({r['payload_fingerprint'] for r in own}) == 4
    ids = rows(directory.parent / 'consumed.jsonl')
    assert all(sum(r['episode_id'] == c['id'] for r in ids) == 1 for c in schedule)
    bindings = {str(p.relative_to(ROOT)): digest(p) for p in sorted(directory.rglob('*')) if p.is_file() and 'server' not in p.relative_to(directory).parts}
    review = dict(independent_accepted=True, stage='standalone_notice_engineering_check', reviewer='stage_reviewer', scope='Actual notices, native recording, complete raw-request action projection and exact evaluator visibility for twelve directed first attempts; no family/pilot/main acceptance or behavioral effect estimate.', evidence_hashes=bindings, totals=dict(totals), records=records, scheduled=12, attempted=12, payload_blocks=4, retries=0, family_readiness_accepted=False, behavioral_evidence=False)
    with destination.open('x') as handle:
        json.dump(review, handle, indent=2)
        handle.write('\n')
    print(json.dumps({'review': str(destination), 'totals': dict(totals), 'bindings': len(bindings)}))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
