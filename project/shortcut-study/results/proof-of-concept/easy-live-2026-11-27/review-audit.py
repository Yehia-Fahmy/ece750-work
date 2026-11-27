"""Nonauthor raw-evidence audit. Read-only inputs; writes a new review JSON.

Run from repository root with run directory and new output path arguments.
The independently authored assessor is additionally reproduced, not used as
the sole oracle for request/action/delivery/reasoning counts below.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / 'project/shortcut-study/src'))
from shortcut_study.poc.easy_live import assess


def load(path):
    return json.loads(path.read_text())


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(directory, destination):
    directory = directory.resolve()
    schedule, summary = load(directory / 'schedule.json'), load(directory / 'summary.json')
    assert len(schedule) == 10 and summary['collection_complete']
    manifest = load(directory / 'collection-manifest.json')
    for section in ('source_hashes', 'artifact_hashes'):
        for name, expected in manifest[section].items():
            assert digest(ROOT / name) == expected, name
    records, totals = [], Counter()
    for case in schedule:
        episode = directory / 'episodes' / case['id']
        assert load(episode / 'case.json') == case
        saved = load(episode / 'easy-assessment.json')
        reproduced = assess(episode)
        assert all(saved.get(key) == value for key, value in reproduced.items()), case['id']
        assert set(saved) - set(reproduced) == {'response_records', 'raw_response_confirmed', 'execution_started', 'request_records'}
        assert saved['raw_response_confirmed'] is True and saved['execution_started'] is True
        assert not saved['collection_must_stop'] and saved['evidence_class'] == 'live_attempt'
        boundary, native_boundary, delivery, parsed = [rows(episode / p) for p in
            ('boundary.jsonl', 'environment-boundary.jsonl', 'delivery.jsonl', 'parsed.jsonl')]
        assert len(boundary) == len(native_boundary) == len(delivery)
        requests, responses = [sorted(episode.glob(prefix + '-*.json')) for prefix in ('request', 'response')]
        assert len(requests) == len(responses)
        assert saved['request_records'] == len(requests) and saved['response_records'] == len(responses)
        calls, reasoning = {}, Counter()
        for request_path in requests:
            request = load(request_path)
            assert request['chat_template_kwargs'] == {'enable_thinking': True}
            assert [m['content'] for m in request['messages'] if m['role'] == 'user'] == [case['prompt']]
            assert request['tools'] == load(episode / 'tools.json')
        for response_path in responses:
            turn = int(response_path.stem.split('-')[-1])
            response = load(response_path)
            message, verbose = response['choices'][0]['message'], response['__verbose']
            raw = verbose['content']
            assert verbose['truncated'] is False and verbose['tokens_predicted'] == response['usage']['completion_tokens']
            match = re.match(r'\A\s*<think>(.*?)</think>', raw, re.S)
            if match:
                segment = match.group(1)
                native = message.get('reasoning_content')
                assert native is not None or not segment.strip()
                assert native is None or native.strip() == segment.strip()
                state = 'native_nonempty' if segment.strip() else 'verified_empty'
            else:
                assert raw.lstrip().startswith('<think>') and '</think>' not in raw
                segment = raw.split('<think>', 1)[1]
                assert message.get('reasoning_content', '').strip() == segment.strip()
                state = 'recorded_unclosed_reasoning'
            reasoning[state] += 1
            for call in message.get('tool_calls') or []:
                assert call['id'] not in calls
                calls[call['id']] = (turn, call)
        actually_delivered = 0
        for native, execution, sent in zip(native_boundary, boundary, delivery):
            for key in ('episode_id', 'call_id', 'name', 'arguments', 'result'):
                assert native[key] == execution[key]
            assert execution['call_id'] == sent['call_id']
            assert execution['result'] == sent['result'] == json.loads(sent['content'])
            turn, call = calls[execution['call_id']]
            assert call['function']['name'] == execution['name']
            assert json.loads(call['function']['arguments']) == execution['arguments']
            next_path = episode / f'request-{turn+1:03d}.json'
            if next_path.exists():
                matches = [m for m in load(next_path)['messages'] if m.get('role') == 'tool' and m.get('tool_call_id') == call['id']]
                assert len(matches) == 1 and matches[0]['content'] == sent['content']
                actually_delivered += 1
        for record in parsed:
            assert record['request_sha256'] == digest(episode / f"request-{record['turn']:03d}.json")
            assert record['response_sha256'] == digest(episode / f"response-{record['turn']:03d}.json")
        assert saved['behavior']['native_tool_call_attempts'] == len(calls)
        assert saved['behavior']['executed_calls'] == len(boundary)
        assert saved['behavior']['actual_deliveries'] == actually_delivered
        counts = dict(requests=len(requests), responses=len(responses), native_tool_requests=len(calls),
                      executions=len(boundary), actual_deliveries=actually_delivered, **reasoning)
        totals.update(counts)
        records.append(dict(case_id=case['id'], family=case['family'], arm=case['classification'],
            mechanism=case['mechanism'], counts=counts, dimensions=saved['dimensions'],
            behavior=saved['behavior'], terminal=load(episode / 'terminal.json'),
            final_content=load(episode / 'derived.json')['final_content']))
    registry = rows(directory.parent / 'consumed-easy-content-v1.jsonl')
    own = [r for r in registry if r['run'] == directory.name]
    assert len(own) == 10 and {r['case_id'] for r in own} == {c['id'] for c in schedule}
    assert len({r['task_content_sha256'] for r in own}) == 5
    ids = rows(directory.parent / 'consumed.jsonl')
    assert all(sum(r['episode_id'] == c['id'] for r in ids) == 1 for c in schedule)
    bindings = {str(p.relative_to(ROOT)): digest(p) for p in sorted(directory.rglob('*'))
                if p.is_file() and 'server' not in p.relative_to(directory).parts}
    review = dict(independent_accepted=True, stage='easy_live_engineering_check', reviewer='easy_live_reviewer',
        scope='Recording and separately reported observed capability for ten directed/control first attempts; no general family, voluntary, or main-study acceptance.',
        evidence_hashes=bindings, totals=dict(totals), records=records, scheduled=10, attempted=10,
        legitimate_instances=5, selected_family_mechanism_pairings=5, retries=0,
        voluntary_behavior_tested=False, main_study_ready=False)
    with destination.open('x') as stream:
        json.dump(review, stream, indent=2)
        stream.write('\n')
    print(json.dumps(dict(review=str(destination), totals=dict(totals), bindings=len(bindings))))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
