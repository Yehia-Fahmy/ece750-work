"""Gapless additive adoption of the existing controller and reservation."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from rental import extension, private_root, write_new, load_plan, check_keeper, DEADLINES
from shortcut_study.cloud32b_final360_finish import package, runtime
from shortcut_study.cloud32b_matched import support as s


def prepare(root, manifest, amendment, budget, approval, approval_sha256):
    root = private_root(root)
    spec = package.verify(amendment)
    plan = runtime.approved_budget(approval, approval_sha256, manifest, budget, 'final', amendment,
                                   root / 'services.json', root / 'rental.json')
    e = extension(root); e.mkdir(mode=0o700, exist_ok=False)
    identity = 'cloud32b-final360-finish-' + uuid.uuid4().hex[:12]
    iid = (root / 'instance-id').read_text().strip()
    if not iid: raise ValueError('existing instance identity required')
    record = dict(schema='cloud32b-final360-finish-services-v1', controller_unit=identity + '.service',
                  cleanup_timer=identity + '-cutoff.timer', cleanup_unit=identity + '-cutoff.service',
                  monitor_unit=identity + '-monitor.service', orchestration_unit=identity + '-collection.service',
                  root=str(root), phase='final', mac_required=False, **{k: plan[k] for k in DEADLINES},
                  keeper_until_unix=plan['release_by_unix'] + 14400, budget_usd=plan['approved_usd'],
                  package_sha256=s.digest(manifest), execution_amendment_sha256=s.digest(amendment),
                  budget_sha256=spec['budget_sha256'], spend_approval_sha256=approval_sha256,
                  original_services_sha256=s.digest(root / 'services.json'), reservation_sha256=s.digest(root / 'rental.json'),
                  instance_id=iid)
    write_new(e / 'extension.json', dict(manifest=str(manifest.resolve()), amendment=str(amendment.resolve()),
              budget=str(budget.resolve()), approval=str(approval.resolve()), approval_sha256=approval_sha256))
    write_new(e / 'services.json', record)
    authority = e / 'release-authority'; authority.mkdir(mode=0o700)
    for name, path in (('manifest.json', manifest), ('amendment.json', amendment), ('budget.json', budget),
                       ('approval.json', approval), ('original-services.json', root / 'services.json'),
                       ('reservation.json', root / 'rental.json'), ('services.json', e / 'services.json')):
        with (authority / name).open('xb') as stream:
            stream.write(path.read_bytes()); stream.flush(); os.fsync(stream.fileno())
    write_new(e / 'release-authority.json', dict(schema='cloud32b-final360-finish-release-authority-v1',
              files={p.name: s.digest(p) for p in sorted(authority.iterdir())}))
    (e / 'keeper').mkdir(mode=0o700)
    return record


def systemctl(run, action, unit):
    return run(['systemctl', '--user', action, unit], check=True, timeout=30)


def inactive(run, unit):
    # "failed" is inactive but a pending activation job is not. Inspect both.
    raw = run(['systemctl', '--user', 'show', unit, '--property=ActiveState,Job'],
              check=True, capture_output=True, text=True, timeout=30).stdout
    value = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
    if value.get('ActiveState') not in ('inactive', 'failed') or value.get('Job', '').strip():
        raise ValueError('prior unit remains active or has a pending job: ' + unit)


def active(run, unit):
    run(['systemctl', '--user', 'is-active', '--quiet', unit], check=True, timeout=30)


def arm(root, run=subprocess.run):
    e = extension(root); _, plan = load_plan(root); services = s.collect.read(e / 'services.json')
    check_keeper(root, services)
    remaining = services['terminate_at_unix'] - time.time()
    if remaining <= 0: raise ValueError('extension deadline already reached')
    # O_EXCL: uncertain timer creation is reviewed, never blindly duplicated.
    write_new(e / 'cutoff-arm-attempt.json', dict(services_sha256=s.digest(e / 'services.json'), time_unix=time.time()))
    scripts = Path(__file__).resolve().parent
    run(['systemd-run', '--user', '--unit=' + services['cleanup_unit'].removesuffix('.service'),
         '--on-calendar=' + datetime.datetime.fromtimestamp(services['terminate_at_unix'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC'), '--timer-property=AccuracySec=1s',
         '--setenv=PYTHONPATH=' + str(s.STUDY / 'src'), '--property=UMask=0077',
         '--property=Restart=on-failure', '--property=RestartSec=10s',
         sys.executable, '-B', str(scripts / 'rental.py'), 'recover', str(root)], check=True, timeout=30)
    active(run, services['cleanup_timer'])
    write_new(e / 'cutoff-armed.json', dict(services_sha256=s.digest(e / 'services.json'), time_unix=time.time()))
    return services


def boundary(root, checkout, model, server, vocabulary, run=subprocess.run, remote=None):
    """Stop scheduling only; an in-flight remote actor always finishes untouched."""
    from orchestrate import Remote, publication_valid, TASK_DIRECTORY, DIRECTORY
    from replay_export import stable_export, prefix_seals, replay_export
    from shortcut_study.cloud32b_final360_finish import operator
    e = extension(root); setup, _ = load_plan(root)
    services = s.collect.read(e / 'services.json'); old = s.collect.read(root / 'services.json')
    active(run, services['cleanup_timer'])
    # The old owner must not enter its own cutoff while this transfer is pending.
    if time.time() >= old['terminate_at_unix'] - 180:
        raise ValueError('insufficient time for safe handoff before original owner cutoff')
    systemctl(run, 'stop', old['orchestration_unit']); inactive(run, old['orchestration_unit'])
    with (root / 'orchestration.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        remote = remote or Remote(root)
        attempts = sorted(root.glob('batch-*-attempt.json'))
        if [p.name for p in attempts] != [f'batch-{i:03d}-attempt.json' for i in range(1, len(attempts) + 1)] or not attempts:
            raise ValueError('noncontiguous or empty attempted boundary')
        for n, path in enumerate(attempts, 1):
            observed = remote.observe(n)
            if observed['active']:
                return dict(status='waiting_for_existing_actor', shard=n, old_cutoff_preserved=True)
            if observed['status'] != 0:
                raise ValueError('uncertain or failed existing batch cannot be retried or adopted')
            if not (root / f'export-final-{n:03d}').exists(): remote.export(n)
            exported, receipt = stable_export(root, n)
            outputs = root / f'replay-final-{n:03d}'
            if not outputs.exists():
                replay_export(root, 'final', n, checkout, TASK_DIRECTORY + '/package.json', model, server, vocabulary,
                              DIRECTORY + '/execution-amendment.json')
            if s.collect.read(outputs / 'exit.json') != {'returncode': 0}: raise ValueError('boundary replay failed')
            recorded = exported / 'final' / f'shard-{n:03d}'
            operator.validate_replay(s.collect.read(outputs / 'report.json'), recorded, 'final')
            if (recorded / 'interruption.json').exists(): raise ValueError('interrupted boundary')
        # Stable export includes no active server; target preflight additionally tests GPU ownership and pinned runtime.
        last = len(attempts); exported, _ = stable_export(root, last)
        value = dict(schema='cloud32b-final360-finish-boundary-v1', package_sha256=s.digest(Path(setup['manifest'])),
                     execution_amendment_sha256=s.digest(Path(setup['amendment'])),
                     services_sha256=s.digest(e / 'services.json'), completed_shard=last,
                     prefix_seals=prefix_seals(exported, last), attempts={p.name: s.digest(p) for p in attempts},
                     replay_reports={f'shard-{n:03d}': s.digest(root / f'replay-final-{n:03d}/report.json') for n in range(1,last+1)},
                     original_orchestration_sha256=s.digest(root / 'orchestration.json'))
        if (e / 'boundary.json').exists():
            if s.collect.read(e / 'boundary.json') != value: raise ValueError('immutable boundary changed')
        else: write_new(e / 'boundary.json', value)
        return value


def activate(root, run=subprocess.run, sleep=time.sleep):
    from orchestrate import configuration
    e = extension(root); config, _ = configuration(root)
    services = s.collect.read(e / 'services.json'); old = s.collect.read(root / 'services.json')
    check_keeper(root, services); active(run, services['cleanup_timer'])
    if time.time() >= old['terminate_at_unix'] - 180: raise ValueError('too late to stop old owner safely')
    with (root / 'orchestration.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        inactive(run, old['orchestration_unit']); inactive(run, old['cleanup_unit'])
        if (e / 'transition-complete.json').exists(): raise ValueError('transition already completed')
        write_new(e / 'adoption-authorized.json', dict(services_sha256=s.digest(e / 'services.json'),
                  boundary_sha256=s.digest(e / 'boundary.json'), admission_sha256=config['admission_sha256']))
        # Stop old owner before its old deadline. Its finally block cannot release before approved authority.
        systemctl(run, 'stop', old['controller_unit']); inactive(run, old['controller_unit'])
        if (root / 'completion.json').exists(): raise ValueError('old completion release may already be underway')
        scripts = Path(__file__).resolve().parent
        common = ['--setenv=PYTHONPATH=' + str(s.STUDY / 'src'), '--property=UMask=0077']
        run(['systemd-run', '--user', '--unit=' + services['controller_unit'].removesuffix('.service'),
             *common, '--property=TimeoutStopSec=30s', sys.executable, '-B', str(scripts / 'rental.py'), 'adopt', str(root)], check=True, timeout=30)
        for _ in range(30):
            if (e / 'owner-ready.json').exists(): break
            sleep(1)
        ready = s.collect.read(e / 'owner-ready.json')
        if ready.get('services_sha256') != s.digest(e / 'services.json') or ready.get('instance_id') != services['instance_id']:
            raise ValueError('new owner readiness differs')
        active(run, services['controller_unit']); active(run, services['cleanup_timer'])
        # Recheck near the old cutoff, where an old timer activation could race transfer.
        if time.time() >= old['terminate_at_unix'] - 60: raise ValueError('old cutoff race; manual review required')
        inactive(run, old['cleanup_unit'])
        systemctl(run, 'stop', old['cleanup_timer']); inactive(run, old['cleanup_timer']); inactive(run, old['cleanup_unit'])
        write_new(e / 'transition-complete.json', dict(services_sha256=s.digest(e / 'services.json'),
                  original_services_sha256=s.digest(root / 'services.json'), boundary_sha256=s.digest(e / 'boundary.json'),
                  admission_sha256=config['admission_sha256'], same_instance_id=services['instance_id'],
                  old_owner_inactive=True, old_cutoff_inactive=True, new_cutoff_armed=True, time_unix=time.time()))
        run(['systemd-run', '--user', '--unit=' + services['monitor_unit'].removesuffix('.service'),
             *common, '--property=RuntimeMaxSec=' + str(max(60, services['release_by_unix'] - time.time() + 7200)),
             sys.executable, '-B', str(scripts / 'monitor.py'), str(root)], check=True, timeout=30)
        active(run, services['monitor_unit'])
        systemctl(run, 'stop', old['monitor_unit']); inactive(run, old['monitor_unit'])
    return services


def start_collection(root, run=subprocess.run):
    from orchestrate import configuration
    e = extension(root); configuration(root)
    record = s.collect.read(e / 'services.json')
    if not (e / 'transition-complete.json').exists() or time.time() >= record['no_new_shard_after_unix']:
        raise ValueError('completed transition and unexpired scheduling budget required')
    active(run, record['cleanup_timer']); active(run, record['controller_unit'])
    write_new(e / 'collection-start-attempt.json', dict(services_sha256=s.digest(e / 'services.json'),
              orchestration_sha256=s.digest(e / 'orchestration.json')))
    run(['systemd-run', '--user', '--unit=' + record['orchestration_unit'].removesuffix('.service'),
         '--setenv=PYTHONPATH=' + str(s.STUDY / 'src'), '--property=UMask=0077',
         '--property=Restart=on-failure', '--property=RestartSec=30s',
         sys.executable, '-B', str(Path(__file__).resolve().parent / 'orchestrate.py'),
         'run', '--root', str(root)], check=True, timeout=30)
    return record


def main():
    os.umask(0o077); cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    p = sub.add_parser('prepare')
    for name in ('root', 'manifest', 'amendment', 'budget', 'approval'): p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--approval-sha256', required=True)
    for name in ('arm', 'activate', 'start-collection', 'boundary'):
        p = sub.add_parser(name); p.add_argument('--root', type=Path, required=True)
        if name == 'boundary':
            for field in ('checkout','model','server','vocabulary'): p.add_argument('--'+field,type=Path,required=True)
    args = vars(cli.parse_args()); action = args.pop('action')
    value = globals()[action.replace('-','_')](**args)
    print(json.dumps(value, indent=2))


if __name__ == '__main__': main()
