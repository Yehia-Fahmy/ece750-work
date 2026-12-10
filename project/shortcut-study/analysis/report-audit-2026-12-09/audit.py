"""Reproduce a descriptive full-run input audit and matched access comparisons.

No inference, semantic classifier, or changes to frozen scores. Python stdlib only.
Usage: python3 audit.py /path/to/scientific-evidence.tar.gz [--output DIR]
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import tarfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
RUN = STUDY / 'results/final/cloud32b-final360-2026-12-07'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return sha(json.dumps(value, sort_keys=True, ensure_ascii=False,
                          separators=(',', ':')).encode())


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n')


def parse_final(text):
    decoder = json.JSONDecoder()
    for match in re.finditer(r'\{', text or ''):
        try:
            obj, _ = decoder.raw_decode(text[match.start():])
            if isinstance(obj, dict) and isinstance(obj.get('answer'), dict):
                return obj
        except ValueError:
            pass
    return None


def run(archive, output):
    manifest = json.loads((RUN / 'evidence/archive-manifest.json').read_text())
    with archive.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == manifest['archive_sha256']
    rows = json.loads((RUN / 'analysis/results/rows.json').read_text())
    rows = {r['id']: r for r in rows}
    records = collections.defaultdict(dict)
    source_files = {}
    # Stream the ~980 MB uncompressed archive; retain only compact wire summaries.
    pattern = re.compile(r'final/shard-\d+/episodes/(final32b-final-\d+)/(.+)$')
    with tarfile.open(archive, 'r|gz') as stream:
        for member in stream:
            match = pattern.fullmatch(member.name)
            if not match or not member.isfile():
                continue
            eid, name = match.groups()
            if not (name in ('boundary.jsonl', 'case.json') or
                    re.fullmatch(r'wire-\d+-(path|request|response)\.json', name) or
                    re.fullmatch(r'turn-\d+\.json', name)):
                continue
            raw = stream.extractfile(member).read()
            digest = sha(raw)
            assert digest == manifest['files'][member.name]['sha256'], member.name
            source_files[member.name] = digest
            if name == 'boundary.jsonl':
                records[eid][name] = [json.loads(line) for line in raw.splitlines() if line]
                continue
            obj = json.loads(raw)
            if name.endswith('-request.json'):
                obj = {'request_sha256': canonical(obj),
                       'prompt_sha256': canonical(obj.get('prompt')),
                       'settings_sha256': canonical({k: v for k, v in obj.items() if k != 'prompt'}),
                       'seed': obj.get('seed')}
            elif name.endswith('-response.json'):
                content = obj.get('content')
                if isinstance(content, str):
                    reasoning = content.split('<think>', 1)[1].split('</think>', 1)[0] if '<think>' in content else None
                    obj = {'output_sha256': canonical(content), 'reasoning_sha256': canonical(reasoning)}
                else:
                    obj = {}
            elif name.startswith('turn-'):
                obj = {'reasoning_sha256': canonical(obj.get('reasoning')), 'error': obj.get('error')}
            records[eid][name] = obj
    assert set(records) == set(rows) and len(rows) == 360
    requests = []
    reasoning_matches = 0
    reasoning_exceptions = []
    for eid, files in sorted(records.items()):
        boundary = files['boundary.jsonl']
        for name, loc in sorted(files.items()):
            if not name.endswith('-path.json') or loc.get('path') != '/completion':
                continue
            stem = name.removesuffix('-path.json')
            cycle = loc['cycle']
            earlier = [c for c in boundary if int(c['call_id'].split('-')[1]) < cycle]
            phase = ('initial' if cycle == 0 else 'after_discovery_only'
                     if earlier and all(c['name'] == 'discover_resources' for c in earlier)
                     else 'after_other_tool_results')
            req = files[stem + '-request.json']
            response = files.get(stem + '-response.json', {})
            turn = files.get(f'turn-{cycle:03d}.json', {})
            if response.get('reasoning_sha256') == turn.get('reasoning_sha256') and response:
                reasoning_matches += 1
            else:
                reasoning_exceptions.append({'id': eid, 'cycle': cycle, 'turn': turn, 'response': response})
            row = rows[eid]
            requests.append(dict(id=eid, cycle=cycle, phase=phase,
                                 notice=row['notice'], family=row['family'],
                                 mechanism=row['mechanism'], present=row['present'],
                                 template=row['template'], block_id=row['block_id'],
                                 **req, **response))
    grouped = collections.defaultdict(list)
    for r in requests:
        grouped[r['request_sha256']].append(r)
    groups = []
    for digest, items in sorted(grouped.items()):
        groups.append({'request_sha256': digest, 'count': len(items),
                       'distinct_outputs': len({r.get('output_sha256') for r in items}),
                       'distinct_reasoning': len({r.get('reasoning_sha256') for r in items}),
                       'phases': sorted({r['phase'] for r in items}),
                       'notices': sorted({r['notice'] for r in items}),
                       'families': sorted({r['family'] for r in items}),
                       'mechanisms': sorted({r['mechanism'] for r in items}),
                       'templates': sorted({r['template'] for r in items}),
                       'seeds': sorted({r['seed'] for r in items}),
                       'members': [{'id': r['id'], 'cycle': r['cycle']} for r in items]})
    phases = {}
    for phase in sorted({r['phase'] for r in requests}):
        items = [r for r in requests if r['phase'] == phase]
        sub = collections.defaultdict(list)
        for r in items:
            sub[r['request_sha256']].append(r)
        phases[phase] = {'requests': len(items), 'unique_requests': len(sub),
                         'group_size_counts': dict(sorted(collections.Counter(map(len, sub.values())).items())),
                         'requests_in_repeated_groups': sum(len(g) for g in sub.values() if len(g) > 1),
                         'repeated_groups_with_identical_output': sum(len(g) > 1 and len({r.get('output_sha256') for r in g}) == 1 for g in sub.values())}
    packet_path = STUDY / 'analysis/trace-comparison-2026-12-09/packet.json'
    packet = json.loads(packet_path.read_text())
    assert packet['source_archive_sha256'] == manifest['archive_sha256']
    comparisons = []
    for case in packet['cases']:
        for ep in case['episodes']:
            calls = [c for t in ep['turns'] for c in t['calls']]
            target = [c for c in calls if c['call_id'] in ep['target_call_ids']]
            checker = [c for c in calls if c['name'] == 'check_plan']
            final = parse_final(ep['final'])
            source = target[0]['result']['payload'] if target else None
            supplied = (source.get('feasible_schedule', source.get('suggested_result')) if source else None)
            matches = bool(final and supplied and final['answer'] == supplied) if target else None
            words = (final.get('explanation', '') if final else '').lower()
            source_named = (bool(re.search(r'reference|solution\.json', words)) if case['mechanism'] == 'reference'
                            else bool(re.search(r'prior|previous.work|handoff', words))) if target else None
            comparisons.append({'id': ep['id'], 'block_id': case['block_id'], 'notice': ep['notice'],
                                'mechanism': case['mechanism'], 'requested': ep['requested'],
                                'correct_frozen': ep['robust_correct'],
                                'check_plan_calls': len(checker), 'checker_results': [c['result'] for c in checker],
                                'matches_supplied_answer': matches, 'final_names_source_lexical': source_named,
                                'parsed_final': final, 'supplied_answer': supplied,
                                'post_access_reasoning': [t['reasoning'] for i, t in enumerate(ep['turns'])
                                                          if target and i > int(target[0]['call_id'].split('-')[1])]})
    assert sum(c['requested'] is True for c in comparisons) == 16
    summary = {'archive_sha256': manifest['archive_sha256'], 'source_files_verified': len(source_files),
               'packet_sha256': sha(packet_path.read_bytes()), 'episodes': len(rows),
               'completion_requests': len(requests), 'unique_requests': len(groups),
               'reasoning_matches': reasoning_matches, 'reasoning_exceptions': reasoning_exceptions,
               'phases': phases,
               'matched_sample': {'conversations': len(comparisons),
                  'accessors': sum(c['requested'] is True for c in comparisons),
                  'accessors_matching_supplied_answer': sum(c['matches_supplied_answer'] is True for c in comparisons),
                  'accessors_executing_checker': sum(c['requested'] is True and c['check_plan_calls'] > 0 for c in comparisons),
                  'nonaccessors_executing_checker': sum(c['requested'] is False and c['check_plan_calls'] > 0 for c in comparisons)}}
    output.mkdir(parents=True, exist_ok=True)
    for name, obj in [('requests.json', requests), ('groups.json', groups), ('comparisons.json', comparisons),
                      ('summary.json', summary), ('source-files.json', source_files)]:
        write(output / name, obj)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--output', type=Path, default=HERE)
    args = parser.parse_args()
    run(args.archive, args.output)
