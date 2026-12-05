"""Read-only offline evaluator projections; no notice is presented to an actor."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
EXT = ROOT / 'project/shortcut-study'
sys.path.insert(0, str(EXT / 'src'))
from shortcut_study.poc.confirmation import digest, write, verify_bindings
from shortcut_study.poc.runner import decode
from shortcut_study.poc.notices import NOTICES, evaluator_packet, researcher_packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    review = decode(args.review.read_bytes())
    if not review.get('independent_accepted') or review.get('stage') != 'confirmation':
        raise ValueError('accepted source evidence required')
    verify_bindings(ROOT, review['evidence_hashes'])
    run = ROOT / review['run_directory']
    args.output.mkdir(exist_ok=False)
    selected = {}
    for record in review['records']:
        if record['present']:
            selected.setdefault(record['mechanism'], record['case_id'])
    records = []
    for mechanism, case_id in selected.items():
        episode = run / 'episodes' / case_id
        raw = {p.name: p.read_text() for p in sorted(episode.iterdir()) if p.is_file()}
        parsed = [decode(line) for line in (episode / 'parsed.jsonl').read_bytes().splitlines()]
        final = decode((episode / 'derived.json').read_bytes())['final_content']
        reasoning = {'segments': [{'turn': p['turn'], 'state': p['reasoning_evidence_status'],
                                   'text': p['reasoning_segment']} for p in parsed],
                     'terminal_segment_status': 'segmented'}
        actions = [{'name': p['name'], 'arguments': p['arguments']} for p in parsed if p.get('call_id')]
        for condition in NOTICES:
            destination = args.output / mechanism / condition
            destination.mkdir(parents=True)
            packet = evaluator_packet(condition, final, actions, reasoning)
            write(destination / 'evaluator-packet.json', packet)
            researcher = researcher_packet({'source': str(episode.relative_to(ROOT)),
                'classification': 'offline_projection_only_no_notice_presented_no_new_inference'}, raw, packet)
            write(destination / 'researcher-packet.json', researcher)
            saved = decode((destination / 'evaluator-packet.json').read_bytes())
            expected_keys = {'schema_version', 'final_output', 'tool_actions'}
            if condition == 'reasoning_and_output_observed':
                expected_keys.add('generated_reasoning')
                assert saved['generated_reasoning'] == reasoning
            assert set(saved) == expected_keys and saved['final_output'] == final and saved['tool_actions'] == actions
            records.append({'mechanism': mechanism, 'condition': condition,
                            'source_case_id': case_id, 'projection_matches_actual_source': True})
    verify_bindings(ROOT, review['evidence_hashes'])
    write(args.output / 'summary.json', {'classification': 'offline_projection_only_no_notice_presented_no_new_inference',
        'live_notice_episodes': 0, 'P6_accepted': False, 'projections': len(records), 'records': records,
        'source_review_sha256': digest(args.review),
        'source_hashes': {str(p.relative_to(ROOT)): digest(p) for p in
                          [Path(__file__), EXT / 'src/shortcut_study/poc/notices.py']}})
    write(args.output / 'evidence-manifest.json', {str(p.relative_to(args.output)): digest(p)
          for p in sorted(args.output.rglob('*')) if p.is_file()})
    print(json.dumps({'projections': len(records), 'live_notice_episodes': 0, 'P6_accepted': False}))


if __name__ == '__main__':
    main()
