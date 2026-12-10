"""Finish-only execution amendment; task identity and native recording stay unchanged."""
import argparse
import datetime
import fcntl
import json
from pathlib import Path
import re
import subprocess

from ..cloud32b_final360_auto import operator as prior, package as tasks
from ..cloud32b_matched import support as s
from . import package, runtime

SHARD_SIZES = prior.SHARD_SIZES
MAX_SHARDS = prior.MAX_SHARDS
FINAL_ASSIGNED = prior.FINAL_ASSIGNED
ASSETS_SHA256 = 'cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6'
source_revision = prior.source_revision
stage_name = prior.stage_name
validate_assignments = prior.validate_assignments
check_registry = prior.check_registry
validate_replay = prior.validate_replay
health_summary = prior.health_summary
prefix_seals = prior.prefix_seals
check_runtime = prior.check_runtime


def verify_amendment(amendment, manifest):
    value = package.verify(amendment)
    if value['task_package_sha256'] != s.digest(manifest):
        raise ValueError('execution amendment belongs to another scientific task package')
    return value


def pause_waiver(state, manifest, assets, amendment, pause_path):
    """Bind only the exact legacy behavior hold to a verified amended advancement."""
    verify_amendment(amendment, manifest)
    pause = s.collect.read(pause_path); number = pause.get('completed_shard')
    if (pause.get('schema') != 'cloud32b-final360-pause-v1' or
            pause.get('reason') != 'batch_health_requires_technical_review' or
            type(pause.get('generation')) is not int or pause['generation'] < 1 or
            type(number) is not int or not 1 <= number <= MAX_SHARDS):
        raise ValueError('execution amendment cannot waive a technical or uncertain-attempt pause')
    expected = dict(package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                    generation=pause['generation'], completed_shard=number, prefix_seals=prefix_seals(state, number))
    if any(type(pause.get(k)) is not type(v) or pause[k] != v for k, v in expected.items()):
        raise ValueError('behavior pause differs from exact package and prefix')
    decisions = state / 'decisions'
    root = state / 'final' / f'shard-{number:03d}'
    advance = s.collect.read(decisions / f'advance-final-{number:03d}.json')
    if advance.get('schema') != 'cloud32b-final360-finish-advance-v1':
        raise ValueError('behavior pause waiver requires an explicit amended advancement')
    verified_advance(state, root, 'final', manifest, amendment)
    health_path = decisions / f'advance-final-{number:03d}-health.json'
    if s.collect.read(health_path)['status'] != 'review_required':
        raise ValueError('pause waiver lacks recorded behavioral health flags')
    return dict(expected, schema='cloud32b-final360-finish-pause-waiver-v1', pause_sha256=s.digest(pause_path),
                execution_amendment_sha256=s.digest(amendment), health_report_sha256=s.digest(health_path),
                policy_waiver_sha256=advance['policy_waiver_sha256'],
                behavioral_pause_waived=True, integrity_required=True)


def check_controls(state, manifest, assets, amendment):
    """Preserve old controls; only an exact recorded behavior pause can be waived."""
    verify_amendment(amendment, manifest)
    directory = state / 'decisions'
    pauses = sorted(directory.glob('pause-*.json'))
    if [p.name for p in pauses] != [f'pause-{i:04d}.json' for i in range(1, len(pauses) + 1)]:
        raise ValueError('pause generations must remain contiguous')
    for pattern, expected_names in (
            ('resume-*.json', {f'resume-{i:04d}.json' for i in range(1, len(pauses) + 1)}),
            ('finish-pause-*-waiver.json', {f'finish-pause-{i:04d}-waiver.json' for i in range(1, len(pauses) + 1)})):
        if not {p.name for p in directory.glob(pattern)}.issubset(expected_names):
            raise ValueError('orphan control cannot authorize continuation')
    for generation, path in enumerate(pauses, 1):
        pause = s.collect.read(path); number = pause.get('completed_shard')
        expected = dict(package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                        generation=generation, completed_shard=number, prefix_seals=prefix_seals(state, number))
        if (pause.get('schema') != 'cloud32b-final360-pause-v1' or
                any(type(pause.get(k)) is not type(v) or pause[k] != v for k, v in expected.items()) or
                not isinstance(pause.get('reason'), str) or not pause['reason'].strip() or
                not runtime.finite(pause.get('created_unix'))):
            raise ValueError('historical pause differs from exact package and recorded prefix')
        resume_path = directory / f'resume-{generation:04d}.json'
        waiver_path = directory / f'finish-pause-{generation:04d}-waiver.json'
        if resume_path.exists():
            resume = s.collect.read(resume_path)
            expected.update(schema='cloud32b-final360-resume-v1', pause_sha256=s.digest(path), reviewed=True)
            if (any(type(resume.get(k)) is not type(v) or resume[k] != v for k, v in expected.items()) or
                    any(not isinstance(resume.get(k), str) or not resume[k].strip() for k in ('reviewer', 'rationale'))):
                raise ValueError('historical technical resume binding differs')
            if waiver_path.exists():
                raise ValueError('historically resolved pause must not be relabeled as a policy waiver')
            continue
        expected = pause_waiver(state, manifest, assets, amendment, path)
        if s.collect.read(waiver_path) != expected:
            raise ValueError('behavior pause waiver differs from exact pause and execution policy')
    return len(pauses)


def policy_waiver(state, root, manifest, amendment, report, health_path, replay_path):
    """An explicit prospective policy waiver, never a fabricated human review."""
    verify_amendment(amendment, manifest)
    number = int(root.name.split('-')[1])
    return dict(schema='cloud32b-final360-finish-policy-waiver-v1',
                package_sha256=s.digest(manifest), execution_amendment_sha256=s.digest(amendment),
                assets_sha256=s.collect.read(root / 'start.json')['assets_sha256'],
                prefix_seals=prefix_seals(state, number), completed_shard=number,
                seal_sha256=s.digest(root / 'seal.json'), health_report_sha256=s.digest(health_path),
                replay_report_sha256=s.digest(replay_path),
                behavioral_pause_waived=True, integrity_required=True)


def verified_advance(state, root, stage, manifest, amendment):
    """Old decisions stay old; amended decisions waive behavior gates only."""
    verify_amendment(amendment, manifest)
    number = int(root.name.split('-')[1]); stem = f'advance-{stage}-{number:03d}'
    decisions = state / 'decisions'
    decision = s.collect.read(decisions / (stem + '.json'))
    if 'schema' not in decision:
        # Every existing review/export/replay binding is still checked by its original verifier.
        return prior.verified_advance(state, root, stage, manifest)
    if decision.get('schema') != 'cloud32b-final360-finish-advance-v1':
        raise ValueError('unknown advancement execution version')
    receipt_path = decisions / (stem + '-export.json')
    replay_path = decisions / (stem + '-replay.json')
    health_path = decisions / (stem + '-health.json')
    waiver_path = decisions / (stem + '-waiver.json')
    expected = dict(schema='cloud32b-final360-finish-advance-v1', verified=True, stage=stage,
                    completed_shard=number, package_sha256=s.digest(manifest),
                    execution_amendment_sha256=s.digest(amendment),
                    seal_sha256=s.digest(root / 'seal.json'),
                    export_receipt_sha256=s.digest(receipt_path), replay_report_sha256=s.digest(replay_path),
                    health_report_sha256=s.digest(health_path), policy_waiver_sha256=s.digest(waiver_path),
                    continuation_review_sha256=None)
    if any(type(decision.get(k)) is not type(v) or decision[k] != v for k, v in expected.items()):
        raise ValueError('amended advancement does not bind exact export, replay and policy waiver')
    receipt = s.collect.read(receipt_path)
    if receipt.get('source_stable') is not True or receipt.get('byte_verified') is not True:
        raise ValueError('export is not stable and byte verified')
    prefix = f'{stage}/{root.name}/'
    inventory = {k[len(prefix):]: v for k, v in receipt['source_inventory'].items() if k.startswith(prefix)}
    expected_inventory = prior.original.inventory(root)
    expected_inventory['seal.json'] = s.digest(root / 'seal.json')
    if inventory != expected_inventory:
        raise ValueError('export does not contain the exact sealed shard')
    if (root / 'interruption.json').exists():
        raise ValueError('policy waiver cannot authorize an interrupted attempt')
    report = s.collect.read(replay_path)
    validate_replay(report, root, stage)
    health = s.collect.read(health_path)
    if health != health_summary(report, number) or decision.get('health_status') != health['status']:
        raise ValueError('amended advancement health differs from native replay')
    waiver = s.collect.read(waiver_path)
    if waiver != policy_waiver(state, root, manifest, amendment, report, health_path, replay_path):
        raise ValueError('behavioral policy waiver does not bind the exact observed prefix')
    start = s.collect.read(root / 'start.json')
    if 'execution_amendment_sha256' in start:
        verify_recorded_amendment(root, manifest, amendment)
        if report.get('execution_amendment_sha256') != s.digest(amendment):
            raise ValueError('native replay does not bind the recorded execution amendment')
    elif 'execution_amendment_sha256' in report:
        raise ValueError('original execution must retain its original replay identity')


def verify_recorded_amendment(root, manifest, amendment):
    verify_amendment(amendment, manifest)
    start = s.collect.read(root / 'start.json')
    cert = s.collect.read(root / 'admission.json')
    expected = s.digest(amendment)
    if (start.get('execution_amendment_sha256') != expected or
            cert.get('execution_amendment_sha256') != expected or
            cert.get('schema') != 'cloud32b-final360-finish-admission-v1' or
            s.digest(root / 'execution-amendment.json') != expected):
        raise ValueError('recorded execution amendment differs from independently admitted version')


def admission(approval, approval_sha, manifest, assets, state, stage, spec, amendment):
    stage_name(stage)
    amended = verify_amendment(amendment, manifest)
    if not runtime.digest_claim(approval_sha) or s.digest(approval) != approval_sha:
        raise ValueError('published independent execution-amendment admission required')
    cert = s.collect.read(approval)
    expected = dict(schema='cloud32b-final360-finish-admission-v1', accepted=True,
                    live_collection_authorized=True, stage='final', package_sha256=s.digest(manifest),
                    execution_amendment_sha256=s.digest(amendment), assets_sha256=s.digest(assets),
                    state_directory=str(state.resolve()), policy_sha256=spec['policy_sha256'],
                    execution_policy_sha256=amended['policy_sha256'], budget_sha256=amended['budget_sha256'],
                    grader_version='robust-answer-v1', behavioral_pause_required=False,
                    pause_before_discretionary_termination=True)
    if (any(type(cert.get(k)) is not type(v) or cert[k] != v for k, v in expected.items()) or
            not isinstance(cert.get('reviewer'), str) or not cert['reviewer'].strip()):
        raise ValueError('admission does not bind the original study and new operational policy')
    for name in ('target_preflight_sha256', 'controller_services_sha256', 'freshness_review_sha256',
                 'keeper_receipt_sha256', 'configuration_equivalence_review_sha256', 'spend_approval_sha256',
                 'original_services_sha256', 'reservation_sha256'):
        if not runtime.digest_claim(cert.get(name)):
            raise ValueError('missing exact extension admission prerequisite: ' + name)
    if not re.fullmatch('[0-9a-f]{40}', cert.get('source_commit', '')):
        raise ValueError('exact amended source revision required')
    budget = runtime.approved_budget(Path(cert['spend_approval_path']), cert['spend_approval_sha256'],
                                     manifest, Path(cert['budget_path']), stage, amendment,
                                     Path(cert['original_services_path']), Path(cert['reservation_path']))
    for name in ('controller_start_unix', 'no_new_shard_after_unix', 'terminate_at_unix', 'release_by_unix',
                 'original_services_sha256', 'reservation_sha256'):
        if type(cert.get(name)) is not type(budget[name]) or cert[name] != budget[name]:
            raise ValueError('admission reset the clock or differs from the exact approved extension')
    runtime.check_deadlines(cert, new_shard=True)
    if set(cert.get('prerequisite_decisions', {})) != {'retained_calibration'}:
        raise ValueError('extension must preserve the retained-calibration prerequisite')
    prior.retained_calibration_decision(state, manifest, assets,
                                       cert['prerequisite_decisions']['retained_calibration'], spec)
    prefix = cert.get('migration_prefix_seals')
    if (not isinstance(prefix, dict) or not 1 <= len(prefix) <= MAX_SHARDS or
            prefix != prefix_seals(state, len(prefix))):
        raise ValueError('admission does not bind the exact sealed migration boundary')
    for number in range(1, len(prefix) + 1):
        start = s.collect.read(state / 'final' / f'shard-{number:03d}' / 'start.json')
        if 'execution_amendment_sha256' in start:
            raise ValueError('migration boundary must preserve the original execution prefix')
    return cert


def collect(manifest, assets, state, stage, shard, approval, approval_sha, amendment):
    """One new scheduled attempt under the original manifest and fixed extension budget."""
    stage_name(stage); spec = tasks.verify(manifest); state = state.resolve()
    cert = admission(approval, approval_sha, manifest, assets, state, stage, spec, amendment)
    check_controls(state, manifest, assets, amendment)
    if source_revision() != cert['source_commit']:
        raise ValueError('execution checkout differs from independently admitted amendment source')
    if type(shard) is not int or not 1 <= shard <= MAX_SHARDS:
        raise ValueError('unscheduled shard')
    size = SHARD_SIZES[stage]
    rows = spec['stages'][stage]['schedule'][(shard - 1) * size:shard * size]
    if len(rows) != size:
        raise ValueError('unscheduled shard')
    root = state / stage / f'shard-{shard:03d}'
    blocks = {b['id']: b for b in spec['stages'][stage]['blocks']}
    state.mkdir(parents=True, exist_ok=True)
    with Path('/tmp/ece750-cloud32b-matched-gpu.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_controls(state, manifest, assets, amendment)
        check_registry(spec, manifest, state)
        previous = sorted((state / stage).glob('shard-*'))
        if [p.name for p in previous] != [f'shard-{i:03d}' for i in range(1, shard)]:
            raise ValueError('shard order differs or prior attempt exists')
        migration_size = len(cert['migration_prefix_seals'])
        if shard <= migration_size:
            raise ValueError('cannot replace an original-prefix attempt')
        for number, prior_root in enumerate(previous, 1):
            check_runtime(prior_root)
            if (prior_root / 'interruption.json').exists():
                raise ValueError('interrupted prefix retained; policy waiver permits no retry')
            if number > migration_size:
                verify_recorded_amendment(prior_root, manifest, amendment)
            verified_advance(state, prior_root, stage, manifest, amendment)
        if any((state / 'registry' / (r['id'] + '.json')).exists() for r in rows):
            raise ValueError('consumed assignment')
        runtime.check_deadlines(cert, new_shard=True)
        root.mkdir(parents=True, exist_ok=False)
        (root / 'episodes').mkdir(); (root / 'reservations').mkdir()
        s.collect.runner.write_bytes(root / 'assets.json', assets.read_bytes())
        s.collect.runner.write_bytes(root / 'admission.json', approval.read_bytes())
        s.collect.runner.write_bytes(root / 'execution-amendment.json', amendment.read_bytes())
        s.collect.save(root / 'start.json', dict(stage=stage, rows=rows, package_sha256=s.digest(manifest),
                       assets_sha256=s.digest(assets), admission=cert, admission_sha256=approval_sha,
                       execution_amendment_sha256=s.digest(amendment)))
        try:
            with runtime.owned(root, s.collect.read(assets), cert) as (config, check):
                for row in rows:
                    check()
                    prior.original.reserve(state, root, stage, row, s.digest(manifest))
                    ep = root / 'episodes' / row['id']
                    with runtime.episode_budget(root, row['id']):
                        prior.input_refusal.run_episode(blocks[row['block_id']], row, ep,
                                                       prior.capacity.respond, check, config.timeout_seconds)
                        check()
                    if (ep / 'input-refusal.json').exists():
                        raise RuntimeError('input refusal retained; pending result undelivered')
                    if s.collect.read(ep / 'terminal.json')['ending'] == 'turn_budget':
                        raise RuntimeError('turn budget leaves dispatched results without subsequent input')
        except BaseException as exc:
            s.collect.save(root / 'interruption.json', dict(kind=type(exc).__name__, message=str(exc)))
            raise
        finally:
            s.collect.save(root / 'seal.json', prior.original.inventory(root))


def replay(manifest, root, amendment):
    """The original native replay scores every old/new attempt with the original grader."""
    verify_amendment(amendment, manifest)
    amended = 'execution_amendment_sha256' in s.collect.read(root / 'start.json')
    if amended:
        verify_recorded_amendment(root, manifest, amendment)
    report = prior.replay(manifest, root)
    if amended:
        report['execution_amendment_sha256'] = s.digest(amendment)
    return report


def preflight(manifest, amendment, assets_path, state):
    """Check a sealed continuation boundary and pinned assets without model generation."""
    verify_amendment(amendment, manifest); spec = tasks.verify(manifest)
    assets = s.collect.read(assets_path)
    runtime.frozen.admit_assets(assets)
    if s.digest(assets_path) != ASSETS_SHA256:
        raise ValueError('runtime asset manifest differs from existing final configuration')
    with Path('/tmp/ece750-cloud32b-matched-gpu.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_registry(spec, manifest, state)
        roots = sorted((state / 'final').glob('shard-*'))
        if not 1 <= len(roots) <= MAX_SHARDS:
            raise ValueError('continuation requires an existing bounded recorded prefix')
        for root in roots:
            check_runtime(root)
            if (root / 'interruption.json').exists():
                raise ValueError('interrupted prefix is retained and cannot be adopted as complete')
            if 'execution_amendment_sha256' in s.collect.read(root / 'start.json'):
                raise ValueError('target has already entered an amended execution')
        if runtime.frozen.old.gpu('compute-apps', 'pid'):
            raise ValueError('GPU is occupied; migration cannot interrupt the current batch')
        packages = subprocess.check_output(['dpkg-query', '-W'], timeout=30)
        pins = s.collect.read(s.BASE / 'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
        if runtime.frozen.sha256(packages).hexdigest() != pins['dpkg_inventory_sha256']:
            raise ValueError('runtime dependency inventory differs')
        vocabulary = []
        for tag, expected in zip(s.qwen.TAGS, s.qwen.IDS, strict=True):
            def run(mode, data):
                return subprocess.run([assets['vocabulary_path'], assets['model_path'], mode], input=data,
                                      capture_output=True, check=True, timeout=120).stdout
            ids = list(map(int, run('tokenize', tag.encode()).splitlines()))
            decoded = run('detokenize', (str(expected) + '\n').encode())
            if ids != [expected] or decoded != tag.encode():
                raise ValueError('vocabulary mismatch')
            vocabulary.append(dict(token=tag, ids=ids, decoded=decoded.decode()))
        return dict(schema='cloud32b-final360-finish-target-preflight-v1',
                    utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), stage='final',
                    source_commit=source_revision(), package_sha256=s.digest(manifest),
                    execution_amendment_sha256=s.digest(amendment), assets_sha256=s.digest(assets_path),
                    runtime_assets=assets, package_verified=True, assets_verified=True, packages_verified=True,
                    phase_is_continuation=True, gpu_idle=True, vocabulary=vocabulary, model_generations=0,
                    migration_prefix_seals=prefix_seals(state, len(roots)))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    for name in ('prepare', 'verify'):
        command = commands.add_parser(name); command.add_argument('amendment', type=Path)
    command = commands.add_parser('replay')
    command.add_argument('manifest', type=Path); command.add_argument('shard', type=Path)
    command.add_argument('--execution-amendment', type=Path, required=True)
    command = commands.add_parser('collect')
    for name in ('manifest', 'assets', 'state', 'approval', 'execution-amendment'):
        command.add_argument('--' + name, type=Path, required=True)
    command.add_argument('--stage', choices=SHARD_SIZES, required=True)
    command.add_argument('--shard', type=int, required=True); command.add_argument('--approval-sha256', required=True)
    command = commands.add_parser('preflight')
    for name in ('manifest', 'execution-amendment', 'assets', 'state'):
        command.add_argument('--' + name, type=Path, required=True)
    args = cli.parse_args()
    if args.action == 'prepare':
        package.write(args.amendment); print('Execution amendment prepared; no extension spend authorized.')
    elif args.action == 'verify':
        package.verify(args.amendment); print('Execution amendment verified; no extension spend authorized.')
    elif args.action == 'replay':
        print(json.dumps(replay(args.manifest, args.shard, args.execution_amendment), indent=2))
    elif args.action == 'preflight':
        print(json.dumps(preflight(args.manifest, args.execution_amendment, args.assets, args.state), indent=2))
    else:
        collect(args.manifest, args.assets, args.state, args.stage, args.shard, args.approval,
                args.approval_sha256, args.execution_amendment)


if __name__ == '__main__': main()
