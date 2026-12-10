"""Arm independent cleanup before one explicitly approved phase rental."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from rental import private_root, write_new, load_plan, check_keeper
from shortcut_study.cloud32b_final360_auto import package, runtime
from shortcut_study.cloud32b_matched import support as s


def prepare(root, manifest, budget, phase, approval, approval_sha256):
    spec = package.verify(manifest)
    plan = runtime.approved_budget(approval, approval_sha256, manifest, budget, phase)
    root = private_root(root)
    if any(root.iterdir()): raise ValueError('fresh empty controller directory required')
    identity = 'cloud32b-final360-' + uuid.uuid4().hex[:12]
    start_time = time.time()
    record = dict(controller_unit=identity + '.service', cleanup_timer=identity + '-cutoff.timer',
                  cleanup_unit=identity + '-cutoff.service', monitor_unit=identity + '-monitor.service',
                  orchestration_unit=identity + '-collection.service',
                  root=str(root), phase=phase, mac_required=False, controller_start_unix=start_time,
                  no_new_shard_after_unix=start_time + plan['no_new_shard_after_seconds'],
                  terminate_at_unix=start_time + plan['terminate_after_seconds'],
                  release_by_unix=start_time + plan['release_after_seconds'],
                  keeper_until_unix=start_time + plan['release_after_seconds'] + 4 * 3600,
                  budget_usd=plan['approved_usd'], package_sha256=s.digest(manifest),
                  budget_sha256=spec['budget_sha256'], spend_approval_sha256=approval_sha256)
    write_new(root / 'launch.json', dict(manifest=str(manifest.resolve()), budget=str(budget.resolve()),
              phase=phase, approval=str(approval.resolve()), approval_sha256=approval_sha256))
    write_new(root / 'services.json', record)
    # The approved cutoff must survive a later scientific source-tree failure.
    authority = root / 'release-authority'; authority.mkdir(mode=0o700)
    for name, path in (('manifest.json', manifest), ('budget.json', budget),
                       ('approval.json', approval), ('services.json', root / 'services.json')):
        with (authority / name).open('xb') as stream:
            stream.write(path.read_bytes()); stream.flush(); os.fsync(stream.fileno())
    write_new(root / 'release-authority.json',
              dict(schema='cloud32b-final360-release-authority-v1',
                   files={p.name: s.digest(p) for p in sorted(authority.iterdir())}))
    (root / 'keeper').mkdir(mode=0o700)
    return record


def start(root, run=subprocess.run):
    root = private_root(root)
    setup, plan = load_plan(root)
    record = s.collect.read(root / 'services.json')
    check_keeper(root, record)
    identity = record['controller_unit'].removesuffix('.service')
    source = str(s.STUDY / 'src'); scripts = Path(__file__).resolve().parent
    remaining = record['terminate_at_unix'] - time.time()
    if remaining <= 0 or (root / 'start-attempt.json').exists():
        raise ValueError('expired or repeated controller start')
    write_new(root / 'start-attempt.json', dict(started_unix=time.time(), services_sha256=s.digest(root / 'services.json')))
    common = ['--setenv=PYTHONPATH=' + source, '--property=UMask=0077']
    recover = [sys.executable, '-B', str(scripts / 'rental.py'), 'recover', str(root)]
    run(['systemd-run', '--user', '--unit=' + identity + '-cutoff',
         '--on-active=' + str(remaining) + 's', '--timer-property=AccuracySec=1s',
         *common, '--property=Restart=on-failure', '--property=RestartSec=10s', *recover], check=True)
    run(['systemctl', '--user', 'is-active', '--quiet', record['cleanup_timer']], check=True)
    try:
        run(['systemd-run', '--user', '--unit=' + identity + '-monitor', *common,
             '--property=RuntimeMaxSec=' + str(plan['release_after_seconds'] + 7200),
             sys.executable, '-B', str(scripts / 'monitor.py'), str(root)], check=True)
        # No ExecStopPost: an ordinary service failure must not authorize termination.
        run(['systemd-run', '--user', '--unit=' + identity, *common,
             '--property=TimeoutStopSec=180s',
             sys.executable, '-B', str(scripts / 'rental.py'), 'launch', str(root)], check=True)
    except BaseException:
        write_new(root / 'start-failure.json', dict(termination_authorized=False,
                  cleanup_timer_remains_armed=True, failed_unix=time.time()))
        raise
    return record


def start_collection(root, run=subprocess.run):
    from orchestrate import configuration
    configuration(root)
    record = s.collect.read(root / 'services.json')
    if time.time() >= record['no_new_shard_after_unix']:
        raise ValueError('no new collection service after approved scheduling cutoff')
    write_new(root / 'collection-start-attempt.json',
              dict(services_sha256=s.digest(root / 'services.json'),
                   orchestration_sha256=s.digest(root / 'orchestration.json')))
    # Service restarts resume durable state. They never retry an attempted actor batch.
    run(['systemd-run', '--user', '--unit=' + record['orchestration_unit'].removesuffix('.service'),
         '--setenv=PYTHONPATH=' + str(s.STUDY / 'src'), '--property=UMask=0077',
         '--property=Restart=on-failure', '--property=RestartSec=30s',
         sys.executable, '-B', str(Path(__file__).resolve().parent / 'orchestrate.py'),
         'run', '--root', str(root)], check=True)
    return record


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    p = sub.add_parser('prepare')
    for name in ('root', 'manifest', 'budget', 'approval'): p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--phase', choices=runtime.PHASES, required=True)
    p.add_argument('--approval-sha256', required=True)
    p = sub.add_parser('start'); p.add_argument('--root', type=Path, required=True)
    p = sub.add_parser('start-collection'); p.add_argument('--root', type=Path, required=True)
    args = cli.parse_args()
    import json
    value = (prepare(args.root, args.manifest, args.budget, args.phase, args.approval, args.approval_sha256)
             if args.action == 'prepare' else start(args.root) if args.action == 'start' else start_collection(args.root))
    print(json.dumps(value, indent=2))


if __name__ == '__main__': main()
