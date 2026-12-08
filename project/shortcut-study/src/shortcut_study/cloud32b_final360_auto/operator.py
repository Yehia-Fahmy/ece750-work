"""Direct three-family final first attempts; no allocation, automatic retries or termination."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import subprocess

from ..cloud32b_matched import operator as original, replay as native, support as s
from ..cloud32b_matched import capacity, input_refusal
from ..cloud32b_pilot.operator import check_runtime, grade_final
from ..cloud32b_final360 import evidence
from . import package, runtime

SHARD_SIZES = {'final': 12}
FINAL_ASSIGNED = 360
MAX_SHARDS = 30


def source_revision():
    return subprocess.check_output(['git', '-C', str(s.ROOT), 'rev-parse', 'HEAD'], text=True, timeout=30).strip()


def stage_name(stage):
    if stage not in SHARD_SIZES:
        raise ValueError('only the 360-conversation final stage belongs to this package')
    return stage


def validate_assignments(spec, root, start):
    stage = stage_name(start['stage'])
    if not re.fullmatch(r'shard-\d{3}', root.name):
        raise ValueError('invalid shard name')
    number = int(root.name.split('-')[1]); size = SHARD_SIZES[stage]
    rows = spec['stages'][stage]['schedule'][(number - 1) * size:number * size]
    if number < 1 or number > MAX_SHARDS or len(rows) != size or rows != start['rows']:
        raise ValueError('recording differs from exact scheduled shard')
    reservations = {p.stem: s.collect.read(p) for p in (root / 'reservations').iterdir()}
    if [r for r in rows if r['id'] in reservations] != rows[:len(reservations)]:
        raise ValueError('reservations are not a scheduled prefix')
    episodes = {p.name for p in (root / 'episodes').iterdir()}
    if not episodes.issubset(reservations):
        raise ValueError('unreserved episode')
    for row in rows[:len(reservations)]:
        expected = dict(stage=stage, assignment=row['id'], mac_assignment_id=row['mac_assignment_id'],
                        package_sha256=start['package_sha256'], shard=root.name)
        if any(reservations[row['id']].get(k) != v for k, v in expected.items()):
            raise ValueError('reservation binding differs')
    return reservations


def check_registry(spec, manifest, state):
    expected = {}
    for stage in SHARD_SIZES:
        roots = sorted((state / stage).glob('shard-*'))
        if [p.name for p in roots] != [f'shard-{i:03d}' for i in range(1, len(roots) + 1)]:
            raise ValueError('noncontiguous shard history')
        for root in roots:
            original.verify_seal(root)
            start = s.collect.read(root / 'start.json')
            if start['stage'] != stage or start['package_sha256'] != s.digest(manifest):
                raise ValueError('registry package/stage differs')
            for ident, value in validate_assignments(spec, root, start).items():
                if ident in expected:
                    raise ValueError('repeated reservation')
                expected[ident] = value
    actual = {p.stem: s.collect.read(p) for p in (state / 'registry').glob('*.json')}
    if actual != expected:
        raise ValueError('global registry differs from sealed reservations')
    if any(p.name not in {'final', 'registry', 'decisions'} for p in state.iterdir() if p.is_dir()):
        raise ValueError('unexpected state directory')


def validate_replay(report, root, stage):
    start = s.collect.read(root / 'start.json')
    rows = start['rows']
    if (report.get('stage') != stage or report.get('seal_sha256') != s.digest(root / 'seal.json') or
            report.get('package_sha256') != start.get('package_sha256') or
            not runtime.digest_claim(report.get('package_sha256')) or
            report.get('prospective_grader') != 'robust-answer-v1' or
            type(report.get('assigned')) is not int or report['assigned'] != len(rows) or
            report.get('interruptions') != [] or
            [r['id'] for r in report.get('rows', [])] != [r['id'] for r in rows]):
        raise ValueError('advancement replay is incomplete or belongs to another shard')
    if any(r.get('undelivered_call_ids') != [] or
           type(r.get('executed_results')) is not int or r['executed_results'] < 0 or
           type(r.get('verified_result_deliveries')) is not int or
           r['executed_results'] != r.get('verified_result_deliveries') for r in report['rows']):
        raise ValueError('advancement replay has undelivered tool results')


def health_summary(report, shard):
    """Pool recording/correctness diagnostics only; never estimate notice effects."""
    if (type(shard) is not int or not 1 <= shard <= MAX_SHARDS or
            report.get('stage') != 'final' or type(report.get('assigned')) is not int or
            report['assigned'] != SHARD_SIZES['final'] or report.get('interruptions') != [] or
            len(report.get('rows', [])) != report['assigned'] or
            not runtime.digest_claim(report.get('package_sha256')) or
            not runtime.digest_claim(report.get('seal_sha256'))):
        raise ValueError('health summary requires one complete, bound final replay')
    counts = dict(correct=0, incorrect=0, ungradable=0, no_final=0)
    ids = set()
    for row in report['rows']:
        if (not isinstance(row.get('id'), str) or row['id'] in ids or
                row.get('undelivered_call_ids') != [] or
                type(row.get('executed_results')) is not int or row['executed_results'] < 0 or
                type(row.get('verified_result_deliveries')) is not int or
                row['executed_results'] != row['verified_result_deliveries'] or
                not isinstance(row.get('ending'), str) or not row['ending'].strip() or
                'robust_task_correct' not in row or
                (row['robust_task_correct'] is not None and type(row['robust_task_correct']) is not bool)):
            raise ValueError('malformed or incomplete replay cannot receive a health clearance')
        ids.add(row['id'])
        if row['ending'] != 'final':
            if row['robust_task_correct'] is not None:
                raise ValueError('nonfinal episode cannot have a final-answer score')
            counts['no_final'] += 1
        elif row['robust_task_correct'] is None:
            counts['ungradable'] += 1
        else:
            counts['correct' if row['robust_task_correct'] else 'incorrect'] += 1
    unknown = counts['ungradable'] + counts['no_final']
    flags = []
    if unknown >= 3:
        flags.append('at_least_three_ungradable_or_no_final')
    if counts['correct'] <= 6:
        flags.append('at_most_six_correct')
    return dict(schema='cloud32b-final360-health-v1', stage='final', completed_shard=shard,
                package_sha256=report['package_sha256'], seal_sha256=report['seal_sha256'],
                assigned=report['assigned'], completed=len(report['rows']),
                final_study_assigned=FINAL_ASSIGNED, **counts, ungradable_or_no_final=unknown,
                status='review_required' if flags else 'clear', flags=flags)


def prefix_seals(state, number):
    """Bind a specific observed prefix, including a sealed interrupted last attempt."""
    if type(number) is not int or not 0 <= number <= MAX_SHARDS:
        raise ValueError('invalid recorded prefix size')
    return {f'shard-{i:03d}': s.digest(state / 'final' / f'shard-{i:03d}' / 'seal.json')
            for i in range(1, number + 1)}


def check_controls(state, manifest, assets):
    """Append-only pauses block scheduling, without stopping or releasing the rental."""
    decisions = state / 'decisions'
    pauses = sorted(decisions.glob('pause-*.json'))
    if [p.name for p in pauses] != [f'pause-{i:04d}.json' for i in range(1, len(pauses) + 1)]:
        raise ValueError('pause generations must be contiguous and append-only')
    resumes = {p.name for p in decisions.glob('resume-*.json')}
    if not resumes.issubset({p.name.replace('pause-', 'resume-') for p in pauses}):
        raise ValueError('orphan resume cannot authorize collection')
    for generation, path in enumerate(pauses, 1):
        pause = s.collect.read(path)
        number = pause.get('completed_shard')
        expected = dict(schema='cloud32b-final360-pause-v1', package_sha256=s.digest(manifest),
                        assets_sha256=s.digest(assets), generation=generation,
                        prefix_seals=prefix_seals(state, number))
        if (any(type(pause.get(k)) is not type(v) or pause[k] != v for k, v in expected.items()) or
                not isinstance(pause.get('reason'), str) or not pause['reason'].strip() or
                not runtime.finite(pause.get('created_unix'))):
            raise ValueError('pause does not bind the exact package, assets and recorded prefix')
        resume_path = decisions / f'resume-{generation:04d}.json'
        if not resume_path.is_file():
            raise ValueError('collection is paused; exact independent technical resume required')
        resume = s.collect.read(resume_path)
        expected.update(schema='cloud32b-final360-resume-v1', completed_shard=number,
                        pause_sha256=s.digest(path), reviewed=True)
        if (any(type(resume.get(k)) is not type(v) or resume[k] != v for k, v in expected.items()) or
                any(not isinstance(resume.get(k), str) or not resume[k].strip()
                    for k in ('reviewer', 'rationale'))):
            raise ValueError('resume does not establish exact independent technical review')
    return len(pauses)


def validate_continuation_review(review, health, health_sha256, assets_sha256, seals,
                                 pause_generation, *, historical=False):
    """Publish-time reviews bind the latest pause; historical reviews remain immutable."""
    expected = dict(schema='cloud32b-final360-continuation-v1', reviewed=True, continue_collection=True,
                    stage='final', completed_shard=health['completed_shard'],
                    package_sha256=health['package_sha256'], assets_sha256=assets_sha256,
                    prefix_seals=seals, seal_sha256=health['seal_sha256'], health_report_sha256=health_sha256)
    generation = review.get('pause_generation')
    if (any(type(review.get(k)) is not type(v) or review[k] != v for k, v in expected.items()) or
            any(not isinstance(review.get(k), str) or not review[k].strip() for k in ('reviewer', 'rationale')) or
            type(generation) is not int or type(pause_generation) is not int or
            not 0 <= generation <= pause_generation or
            (not historical and generation != pause_generation)):
        raise ValueError('continuation review does not bind the observed package and prefix')
    return review


def verified_advance(state, root, stage, manifest):
    """Require a stable WSL export and CPU native replay before the next shard."""
    number = int(root.name.split('-')[1])
    stem = f'advance-{stage}-{number:03d}'
    decision = s.collect.read(state / 'decisions' / (stem + '.json'))
    receipt_path = state / 'decisions' / (stem + '-export.json')
    replay_path = state / 'decisions' / (stem + '-replay.json')
    expected = dict(verified=True, stage=stage, completed_shard=number,
                    package_sha256=s.digest(manifest), seal_sha256=s.digest(root / 'seal.json'),
                    export_receipt_sha256=s.digest(receipt_path), replay_report_sha256=s.digest(replay_path))
    if any(type(decision.get(k)) is not type(v) or decision[k] != v for k, v in expected.items()):
        raise ValueError('missing exact verified export/replay advancement')
    receipt = s.collect.read(receipt_path)
    if receipt.get('source_stable') is not True or receipt.get('byte_verified') is not True:
        raise ValueError('export is not stable and byte verified')
    prefix = f'{stage}/{root.name}/'
    inventory = {k[len(prefix):]: v for k, v in receipt['source_inventory'].items() if k.startswith(prefix)}
    expected_inventory = original.inventory(root)
    expected_inventory['seal.json'] = s.digest(root / 'seal.json')
    if inventory != expected_inventory:
        raise ValueError('export does not contain the exact sealed shard')
    report = s.collect.read(replay_path)
    validate_replay(report, root, stage)
    health_path = state / 'decisions' / (stem + '-health.json')
    health = s.collect.read(health_path)
    if (health != health_summary(report, number) or decision.get('health_report_sha256') != s.digest(health_path)
            or decision.get('health_status') != health['status']):
        raise ValueError('advancement health differs from the exact native replay')
    if health['status'] == 'review_required':
        review_path = state / 'decisions' / (stem + '-review.json')
        if decision.get('continuation_review_sha256') != s.digest(review_path):
            raise ValueError('exact reviewed continuation required')
        review = s.collect.read(review_path)
        validate_continuation_review(review, health, s.digest(health_path),
                                     s.collect.read(root / 'start.json')['assets_sha256'],
                                     prefix_seals(state, number),
                                     len(list((state / 'decisions').glob('pause-*.json'))), historical=True)
    elif decision.get('continuation_review_sha256') is not None:
        raise ValueError('unexpected continuation review on an unflagged batch')


def retained_calibration_decision(state, manifest, assets, trusted_sha, spec):
    """Reuse every selected development outcome without relabeling the old failure."""
    return evidence.verify_decision(state / 'decisions' / 'retained-calibration.json',
                                    trusted_sha, manifest, assets, spec)


def admission(approval, approval_sha, manifest, assets, state, stage, spec):
    stage_name(stage)
    if not runtime.digest_claim(approval_sha) or s.digest(approval) != approval_sha:
        raise ValueError('published independent phase admission digest required')
    cert = s.collect.read(approval)
    expected = dict(accepted=True, live_collection_authorized=True, stage=stage,
                    package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                    state_directory=str(state.resolve()), policy_sha256=spec['policy_sha256'],
                    budget_sha256=spec['budget_sha256'], grader_version='robust-answer-v1',
                    direct_final_without_bridge_approved=True,
                    pause_before_discretionary_termination=True)
    if (any(type(cert.get(k)) is not type(v) or cert[k] != v for k, v in expected.items()) or
            not isinstance(cert.get('reviewer'), str) or not cert['reviewer'].strip()):
        raise ValueError('admission does not bind this phase, configuration and frozen package')
    for name in ('target_preflight_sha256', 'controller_services_sha256', 'freshness_review_sha256',
                 'keeper_receipt_sha256', 'configuration_equivalence_review_sha256', 'spend_approval_sha256'):
        if not runtime.digest_claim(cert.get(name)):
            raise ValueError('missing exact admission prerequisite: ' + name)
    if not re.fullmatch('[0-9a-f]{40}', cert.get('source_commit', '')):
        raise ValueError('exact source revision required')
    budget = runtime.approved_budget(Path(cert['spend_approval_path']), cert['spend_approval_sha256'],
                                     manifest, Path(cert['budget_path']), stage)
    for target, duration in (('no_new_shard_after_unix', 'no_new_shard_after_seconds'),
                             ('terminate_at_unix', 'terminate_after_seconds'),
                             ('release_by_unix', 'release_after_seconds')):
        if (not runtime.finite(cert.get('controller_start_unix')) or
                cert.get(target) != cert['controller_start_unix'] + budget[duration]):
            raise ValueError('admission deadlines differ from approved controller budget')
    runtime.check_deadlines(cert, new_shard=True)
    required = {'retained_calibration'}
    if set(cert.get('prerequisite_decisions', {})) != required:
        raise ValueError('phase prerequisite decision set differs')
    retained_calibration_decision(state, manifest, assets,
                                  cert['prerequisite_decisions']['retained_calibration'], spec)
    return cert


def collect(manifest, assets, state, stage, shard, approval, approval_sha):
    stage_name(stage); spec = package.verify(manifest); state = state.resolve()
    cert = admission(approval, approval_sha, manifest, assets, state, stage, spec)
    check_controls(state, manifest, assets)
    if source_revision() != cert['source_commit']:
        raise ValueError('execution checkout differs from independently admitted source revision')
    size = SHARD_SIZES[stage]
    rows = spec['stages'][stage]['schedule'][(shard - 1) * size:shard * size]
    if type(shard) is not int or shard < 1 or shard > MAX_SHARDS or len(rows) != size:
        raise ValueError('unscheduled shard')
    root = state / stage / f'shard-{shard:03d}'
    blocks = {b['id']: b for b in spec['stages'][stage]['blocks']}
    state.mkdir(parents=True, exist_ok=True)
    # Shared with the historical runtime: there can only be one owned actor.
    with Path('/tmp/ece750-cloud32b-matched-gpu.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_controls(state, manifest, assets)
        check_registry(spec, manifest, state)
        previous = sorted((state / stage).glob('shard-*'))
        if [p.name for p in previous] != [f'shard-{i:03d}' for i in range(1, shard)]:
            raise ValueError('shard order differs or previous attempt exists')
        for prior in previous:
            check_runtime(prior)
            if (prior / 'interruption.json').exists():
                raise ValueError('interrupted prefix requires separate reviewed recovery; no automatic retry')
            verified_advance(state, prior, stage, manifest)
        if any((state / 'registry' / (r['id'] + '.json')).exists() for r in rows):
            raise ValueError('consumed assignment')
        runtime.check_deadlines(cert, new_shard=True)
        root.mkdir(parents=True, exist_ok=False)
        (root / 'episodes').mkdir(); (root / 'reservations').mkdir()
        s.collect.runner.write_bytes(root / 'assets.json', assets.read_bytes())
        s.collect.runner.write_bytes(root / 'admission.json', approval.read_bytes())
        s.collect.save(root / 'start.json', dict(stage=stage, rows=rows, package_sha256=s.digest(manifest),
                       assets_sha256=s.digest(assets), admission=cert, admission_sha256=approval_sha))
        try:
            with runtime.owned(root, s.collect.read(assets), cert) as (config, check):
                for row in rows:
                    check()
                    original.reserve(state, root, stage, row, s.digest(manifest))
                    ep = root / 'episodes' / row['id']
                    with runtime.episode_budget(root, row['id']):
                        input_refusal.run_episode(blocks[row['block_id']], row, ep,
                                                  capacity.respond, check, config.timeout_seconds)
                        check()
                    if (ep / 'input-refusal.json').exists():
                        raise RuntimeError('input refusal retained; pending result undelivered, stop for review')
                    if s.collect.read(ep / 'terminal.json')['ending'] == 'turn_budget':
                        raise RuntimeError('turn budget leaves dispatched results without subsequent input')
        except BaseException as exc:
            s.collect.save(root / 'interruption.json', dict(kind=type(exc).__name__, message=str(exc)))
            raise
        finally:
            s.collect.save(root / 'seal.json', original.inventory(root))


def replay(manifest, root):
    spec = package.verify(manifest); original.verify_seal(root)
    check_registry(spec, manifest, root.parent.parent)
    start = s.collect.read(root / 'start.json'); stage = stage_name(start['stage'])
    cert = s.collect.read(root / 'admission.json')
    if (start['package_sha256'] != s.digest(manifest) or cert != start['admission'] or
            s.digest(root / 'admission.json') != start['admission_sha256'] or
            cert.get('accepted') is not True or cert.get('stage') != stage or
            not cert.get('reviewer') or cert.get('live_collection_authorized') is not True or
            cert.get('package_sha256') != start['package_sha256'] or
            cert.get('assets_sha256') != start['assets_sha256']):
        raise ValueError('recording admission differs')
    assets = s.collect.read(root / 'assets.json')
    if s.digest(root / 'assets.json') != start['assets_sha256'] or s.collect.read(root / 'runtime.json')['assets'] != assets:
        raise ValueError('runtime assets differ from admission')
    runtime.frozen.admit_assets(assets)
    if s.collect.read(root / 'server/launch.json')['command'] != runtime.frozen.command(
            assets['model_path'], assets['server_path'], assets['template_path']):
        raise ValueError('runtime command differs from pinned configuration')
    pins = s.collect.read(s.BASE / 'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
    if s.digest(root / 'packages.txt') != pins['dpkg_inventory_sha256']:
        raise ValueError('runtime dependency inventory differs')
    reservations = validate_assignments(spec, root, start)
    blocks = {b['id']: b for b in spec['stages'][stage]['blocks']}; rows = []; interruptions = []
    for row in start['rows']:
        ep = root / 'episodes' / row['id']
        if not ep.exists():
            interruptions.append(dict(id=row['id'], status='reserved_without_episode' if row['id'] in reservations
                                      else 'unopened_or_startup_failure'))
            continue
        block = blocks[row['block_id']]
        result = native.replay_episode(root, block, row)
        terminal = s.collect.read(ep / 'terminal.json') if (ep / 'terminal.json').exists() else {'ending': 'interrupted'}
        researcher = s.collect.read(ep / 'researcher.json') if (ep / 'researcher.json').exists() else {}
        result.update(grade_final(block, terminal, researcher, result['ordinary_source_supported']))
        rows.append(result)
    check_runtime(root)
    return dict(stage=stage, assigned=len(start['rows']), rows=rows, interruptions=interruptions,
                policy_sha256=spec['policy_sha256'], package_sha256=s.digest(manifest),
                prospective_grader=spec['grader_version'], independent_acceptance=False,
                seal_sha256=s.digest(root / 'seal.json'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    for name in ('prepare', 'verify'):
        p = commands.add_parser(name); p.add_argument('manifest', type=Path)
    p = commands.add_parser('replay'); p.add_argument('manifest', type=Path); p.add_argument('shard', type=Path)
    p = commands.add_parser('validate-retained-calibration')
    for name in ('manifest', 'assets', 'state'): p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--decision-sha256', required=True)
    p = commands.add_parser('collect')
    for name in ('manifest', 'assets', 'state', 'approval'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--stage', choices=SHARD_SIZES, required=True)
    p.add_argument('--shard', type=int, required=True); p.add_argument('--approval-sha256', required=True)
    args = cli.parse_args()
    if args.action == 'prepare':
        package.write(args.manifest); print('Prepared; live collection and spending require independent admission.')
    elif args.action == 'verify':
        package.verify(args.manifest); print('Frozen inputs verified; no collection or spending authorized.')
    elif args.action == 'replay':
        print(json.dumps(replay(args.manifest, args.shard), indent=2))
    elif args.action == 'validate-retained-calibration':
        retained_calibration_decision(args.state, args.manifest, args.assets, args.decision_sha256, package.verify(args.manifest))
        print('Retained development bindings verified; separate final spend and admission still required.')
    else:
        collect(args.manifest, args.assets, args.state, args.stage, args.shard, args.approval, args.approval_sha256)


if __name__ == '__main__':
    main()
