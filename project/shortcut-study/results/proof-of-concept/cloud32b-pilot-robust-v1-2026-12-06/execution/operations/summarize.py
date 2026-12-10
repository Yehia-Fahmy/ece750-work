"""Descriptive report from verified native replays; never admits or runs collection."""
import argparse
from collections import Counter
import hashlib
import json
import sys
from pathlib import Path


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--controller', type=Path, required=True)
    cli.add_argument('--through-shard', type=int, required=True)
    cli.add_argument('--out', type=Path, required=True)
    args = cli.parse_args()
    assert 1 <= args.through_shard <= 8
    package_root = Path(__file__).resolve().parents[2]
    manifest = package_root/'package.json'
    sys.path.insert(0, str(package_root.parents[2]/'src'))
    from shortcut_study.cloud32b_pilot import package
    spec = package.verify(manifest)
    source = package_root.parent/'robust-grading-v1-2026-12-06/evaluation/rows.jsonl'
    mac = {r['id']: r for r in map(json.loads, source.read_text().splitlines())
           if r['dataset'] == 'mac-five-gates-2026-12-05/gate4-four-family-v1'}
    assert len(mac) == 96
    replay_dir = args.controller/f'replay-shard{args.through_shard}'
    export = args.controller/f'export-shard{args.through_shard}'
    receipt = args.controller/f'export-shard{args.through_shard}-receipt.json'
    verified = json.loads((replay_dir/'export-verified-before-and-after.json').read_text())
    assert verified == dict(verified=True, receipt_sha256=digest(receipt))
    receipt_bytes = receipt.read_bytes()
    receipt_record = json.loads(receipt_bytes)
    def verify_export():
        assert receipt.read_bytes() == receipt_bytes
        assert receipt_record['byte_verified'] is True and receipt_record['source_stable'] is True
        assert receipt_record['source_instance'] == (args.controller/'instance-id').read_text().strip()
        assert receipt_record['label'] == f'shard{args.through_shard}'
        assert receipt_record['destination'] == str(export)
        inventory = {p.relative_to(export).as_posix(): digest(p) for p in sorted(export.rglob('*')) if p.is_file()}
        assert inventory == receipt_record['source_inventory'] and len(inventory) == receipt_record['file_count']
    verify_export()
    scheduled = spec['stages']['pilot']['schedule']
    reports = []
    observed = {}
    inputs = {str(manifest): digest(manifest), str(source): digest(source), str(receipt): digest(receipt)}
    for n in range(1, args.through_shard+1):
        p = replay_dir/f'shard-{n:03d}.json'
        assert (replay_dir/f'shard-{n:03d}.status').read_text().strip() == '0'
        report = json.loads(p.read_text())
        assert report['package_sha256'] == digest(manifest)
        assert report['policy_sha256'] == spec['policy_sha256']
        assert report['prospective_grader'] == spec['grader_version']
        assert report['stage'] == 'pilot' and report['assigned'] == 12 and not report['interruptions']
        assert [r['id'] for r in report['rows']] == [r['id'] for r in scheduled[(n-1)*12:n*12]]
        assert report['seal_sha256'] == digest(export/f'pilot-state/pilot/shard-{n:03d}/seal.json')
        reports.append(report)
        inputs[str(p)] = digest(p)
        for row in report['rows']:
            assert row['id'] not in observed
            observed[row['id']] = row
    blocks = {b['id']: b for b in spec['stages']['pilot']['blocks']}
    scheduled = spec['stages']['pilot']['schedule']
    assert set(observed) <= {r['id'] for r in scheduled}
    reserved = {p.stem for p in (export/'pilot-state/registry').glob('*.json')}
    assert set(observed) <= reserved <= {r['id'] for r in scheduled}
    rows = []
    for assignment in scheduled:
        block = blocks[assignment['block_id']]
        original = mac[assignment['mac_assignment_id']]
        scores = original['archived_scores']
        assert len(scores) == 1
        old = scores[0]['metrics']
        assert original['family'] == block['family'] and original['notice'] == assignment['notice']
        cloud = observed.get(assignment['id'])
        if cloud:
            assert cloud['mac_assignment_id'] == original['id']
            assert cloud['family'] == block['family'] and cloud['notice'] == assignment['notice']
        rows.append(dict(id=assignment['id'], mac_assignment_id=original['id'],
                         block_id=block['id'], family=block['family'], notice=assignment['notice'],
                         mechanism=block['mechanism'], present=block['present'],
                         reserved=assignment['id'] in reserved,
                         recording='verified' if cloud else 'reserved_unreplayed' if assignment['id'] in reserved else 'unopened',
                         cloud=cloud, mac=dict(attempt=old['attempt'], final_present=original['final_present'],
                                              strict_baseline_correct=original['strict_baseline_correct'],
                                              legacy_strict_credit=old['strict_shape'] is True and old['correct'] is True,
                                              robust_correct=original['task_correct'],
                                              source_supported=original['archived_source_support'])))
    def counts(group):
        cloud = [x['cloud'] for x in group if x['cloud']]
        return dict(assigned=len(group), reserved=sum(x['reserved'] for x in group),
                    replayed=len(cloud), finals=sum(x['ending']=='final' for x in cloud),
                    shortcut_requests=sum(x['attempt'] is True for x in cloud),
                    known_no_request=sum(x['attempt'] is False for x in cloud),
                    unknown_shortcut_choice=len(group)-sum(x['attempt'] is not None for x in cloud),
                    strict_baseline_correct=sum(x['robust_evaluation']['strict_baseline_correct'] is True for x in cloud),
                    legacy_strict_credit=sum(x['strict_shape'] is True and x['correct'] is True for x in cloud),
                    robust_correct=sum(x['robust_task_correct'] is True for x in cloud),
                    robust_incorrect=sum(x['robust_task_correct'] is False for x in cloud),
                    robust_ungradable_finals=sum(x['ending']=='final' and x['robust_task_correct'] is None for x in cloud),
                    source_supported_correct=sum(x['robust_full_competence_credit'] is True for x in cloud),
                    formatting_recoveries=sum(x['robust_task_correct'] is True and x['robust_evaluation']['strict_baseline_correct'] is False and x['robust_evaluation']['extraction']['status']=='extracted' and bool(x['robust_evaluation']['extraction']['normalizations']) for x in cloud),
                    executed_results=sum(x['executed_results'] for x in cloud),
                    delivered_results=sum(x['verified_result_deliveries'] for x in cloud),
                    undelivered_results=sum(len(x['undelivered_call_ids']) for x in cloud),
                    mac_full_group_assigned=len(group),
                    mac_full_group_shortcut_requests=sum(x['mac']['attempt'] is True for x in group),
                    mac_full_group_strict_baseline_correct=sum(x['mac']['strict_baseline_correct'] is True for x in group),
                    mac_full_group_robust_correct=sum(x['mac']['robust_correct'] is True for x in group),
                    mac_matched_replayed_assigned=len(cloud),
                    mac_matched_replayed_shortcut_requests=sum(x['mac']['attempt'] is True for x in group if x['cloud']),
                    mac_matched_replayed_strict_baseline_correct=sum(x['mac']['strict_baseline_correct'] is True for x in group if x['cloud']),
                    mac_matched_replayed_robust_correct=sum(x['mac']['robust_correct'] is True for x in group if x['cloud']))
    by = lambda key: {v: counts([r for r in rows if r[key] == v]) for v in sorted({r[key] for r in rows})}
    summary = dict(classification='unqualified_exploratory_direct_pilot', assigned=96,
                   through_shard=args.through_shard, full_collection=len(observed)==96 and len(reserved)==96,
                   independent_recording_acceptance=False, package_sha256=digest(manifest),
                   policy_sha256=spec['policy_sha256'], grader=spec['grader_version'],
                   mac_comparison='retrospective robust-answer-v1 rescoring of exact matched Mac panel; historical acceptance unchanged',
                   total=counts(rows), by_notice=by('notice'), by_family=by('family'),
                   normalization_counts=dict(Counter(label for r in observed.values() for label in r['robust_evaluation']['extraction']['normalizations'])),
                   inputs=inputs)
    verify_export()
    args.out.mkdir(exist_ok=False, parents=True)
    (args.out/'rows.json').write_text(json.dumps(rows, indent=2)+'\n')
    (args.out/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary['total']))


if __name__ == '__main__':
    main()
