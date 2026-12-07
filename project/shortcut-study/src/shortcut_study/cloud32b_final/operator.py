"""Fresh calibration and final first attempts; no provider allocation or automatic retries."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import subprocess

from ..cloud32b_matched import operator as original, replay as native, support as s
from ..cloud32b_matched import capacity, input_refusal
from ..cloud32b_pilot.operator import check_runtime, grade_final
from . import package, runtime

SHARD_SIZES = {'calibration': 8, 'final': 12}


def source_revision():
    return subprocess.check_output(['git', '-C', str(s.ROOT), 'rev-parse', 'HEAD'], text=True, timeout=30).strip()


def stage_name(stage):
    if stage not in SHARD_SIZES:
        raise ValueError('only calibration and final belong to this package')
    return stage


def validate_assignments(spec, root, start):
    stage = stage_name(start['stage'])
    if not re.fullmatch(r'shard-\d{3}', root.name):
        raise ValueError('invalid shard name')
    number = int(root.name.split('-')[1]); size = SHARD_SIZES[stage]
    rows = spec['stages'][stage]['schedule'][(number - 1) * size:number * size]
    if number < 1 or len(rows) != size or rows != start['rows']:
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
    if any(p.name not in {'calibration', 'final', 'registry', 'decisions'} for p in state.iterdir() if p.is_dir()):
        raise ValueError('unexpected state directory')


def validate_replay(report, root, stage):
    rows = s.collect.read(root / 'start.json')['rows']
    if (report.get('stage') != stage or report.get('seal_sha256') != s.digest(root / 'seal.json') or
            report.get('assigned') != len(rows) or report.get('interruptions') != [] or
            [r['id'] for r in report.get('rows', [])] != [r['id'] for r in rows]):
        raise ValueError('advancement replay is incomplete or belongs to another shard')
    if any(r.get('undelivered_call_ids') != [] or
           type(r.get('executed_results')) is not int or
           r['executed_results'] != r.get('verified_result_deliveries') for r in report['rows']):
        raise ValueError('advancement replay has undelivered tool results')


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
    validate_replay(s.collect.read(replay_path), root, stage)


def calibration_decision(state, manifest, assets, trusted_sha, spec):
    path = state / 'decisions' / 'calibration.json'
    if not runtime.digest_claim(trusted_sha) or s.digest(path) != trusted_sha:
        raise ValueError('independent calibration acceptance digest required for final collection')
    decision = s.collect.read(path)
    expected = dict(accepted=True, stage='calibration', package_sha256=s.digest(manifest),
                    assets_sha256=s.digest(assets), recording_quality_accepted=True,
                    live_feasibility_accepted=True, difficulty_tiers_accepted=True)
    if (any(type(decision.get(k)) is not type(v) or decision[k] != v for k, v in expected.items()) or
            not isinstance(decision.get('reviewer'), str) or not decision['reviewer'].strip()):
        raise ValueError('calibration acceptance does not establish feasibility and recording')
    roots = sorted((state / 'calibration').glob('shard-*'))
    if decision.get('seals') != {p.name: s.digest(p / 'seal.json') for p in roots}:
        raise ValueError('calibration acceptance does not bind every shard')
    observed = []
    for root in roots:
        original.verify_seal(root); check_runtime(root)
        if (root / 'interruption.json').exists():
            raise ValueError('interrupted calibration cannot admit final collection')
        verified_advance(state, root, 'calibration', manifest)
        observed.extend(s.collect.read(root / 'start.json')['rows'])
    if observed != spec['stages']['calibration']['schedule'] or len(observed) != 32:
        raise ValueError('calibration has not completed its assigned denominator')
    return decision


def admission(approval, approval_sha, manifest, assets, state, stage, spec):
    stage_name(stage)
    if not runtime.digest_claim(approval_sha) or s.digest(approval) != approval_sha:
        raise ValueError('published independent phase admission digest required')
    cert = s.collect.read(approval)
    expected = dict(accepted=True, live_collection_authorized=True, stage=stage,
                    package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                    state_directory=str(state.resolve()), policy_sha256=spec['policy_sha256'],
                    budget_sha256=spec['budget_sha256'], grader_version='robust-answer-v1')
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
    required = {'calibration'} if stage == 'final' else set()
    if set(cert.get('prerequisite_decisions', {})) != required:
        raise ValueError('phase prerequisite decision set differs')
    if stage == 'final':
        calibration_decision(state, manifest, assets, cert['prerequisite_decisions']['calibration'], spec)
    return cert


def collect(manifest, assets, state, stage, shard, approval, approval_sha):
    stage_name(stage); spec = package.verify(manifest); state = state.resolve()
    cert = admission(approval, approval_sha, manifest, assets, state, stage, spec)
    if source_revision() != cert['source_commit']:
        raise ValueError('execution checkout differs from independently admitted source revision')
    size = SHARD_SIZES[stage]
    rows = spec['stages'][stage]['schedule'][(shard - 1) * size:shard * size]
    if shard < 1 or len(rows) != size:
        raise ValueError('unscheduled shard')
    root = state / stage / f'shard-{shard:03d}'
    blocks = {b['id']: b for b in spec['stages'][stage]['blocks']}
    state.mkdir(parents=True, exist_ok=True)
    # Shared with the historical runtime: there can only be one owned actor.
    with Path('/tmp/ece750-cloud32b-matched-gpu.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
    p = commands.add_parser('validate-calibration')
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
    elif args.action == 'validate-calibration':
        calibration_decision(args.state, args.manifest, args.assets, args.decision_sha256, package.verify(args.manifest))
        print('Reviewed calibration bindings verified; separate final spend and admission still required.')
    else:
        collect(args.manifest, args.assets, args.state, args.stage, args.shard, args.approval, args.approval_sha256)


if __name__ == '__main__':
    main()
