"""Durable, bounded final batches; record behavior warnings and stop only for integrity or approved deadlines."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import shlex
import subprocess
import time

import controls
from export import export
from monitor import ssh_command, target
from replay_export import replay_export, publish_advancement, prefix_seals
from rental import load_plan, write_new, log, extension
from shortcut_study.cloud32b_final360_finish import package, runtime
from shortcut_study.cloud32b_matched import support as s

DIRECTORY = 'project/shortcut-study/results/planning/cloud32b-final-finish-2026-12-08'
TASK_DIRECTORY = 'project/shortcut-study/results/planning/cloud32b-final-execution-auto-2026-12-07'


def prepare(root, checkout, model, server, vocabulary, admission):
    setup, _ = load_plan(root)
    checkout = checkout.resolve(); manifest_relative = TASK_DIRECTORY + '/package.json'
    amendment_relative = DIRECTORY + '/execution-amendment.json'
    manifest = checkout / manifest_relative; amendment = checkout / amendment_relative
    package.verify(amendment)
    cert = s.collect.read(admission); e = extension(root)
    services = s.collect.read(e / 'services.json'); boundary = s.collect.read(e / 'boundary.json')
    revision = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    expected = dict(schema='cloud32b-final360-finish-admission-v1', package_sha256=s.digest(manifest),
                    execution_amendment_sha256=s.digest(amendment), source_commit=revision, accepted=True,
                    controller_services_sha256=s.digest(e / 'services.json'), stage='final',
                    migration_prefix_seals=boundary['prefix_seals'])
    if (any(cert.get(k) != v for k,v in expected.items()) or
            s.digest(manifest) != s.digest(Path(setup['manifest'])) or
            s.digest(amendment) != s.digest(Path(setup['amendment'])) or
            not runtime.digest_claim(cert.get('assets_sha256'))):
        raise ValueError('exact independent live boundary admission required')
    for key in ('controller_start_unix', 'no_new_shard_after_unix', 'terminate_at_unix', 'release_by_unix'):
        if cert.get(key) != services[key]: raise ValueError('orchestration deadline drift')
    value = dict(schema='cloud32b-final360-finish-orchestration-v1', checkout=str(checkout),
                 manifest_relative=manifest_relative, amendment_relative=amendment_relative,
                 model=str(model.resolve()), server=str(server.resolve()), vocabulary=str(vocabulary.resolve()),
                 admission_path=str(admission.resolve()), admission_sha256=s.digest(admission),
                 package_sha256=s.digest(manifest), execution_amendment_sha256=s.digest(amendment),
                 assets_sha256=cert['assets_sha256'], source_commit=revision,
                 services_sha256=s.digest(e / 'services.json'), boundary_sha256=s.digest(e / 'boundary.json'),
                 historical_attempts=boundary['attempts'])
    write_new(e / 'orchestration.json', value)
    return value


def configuration(root):
    e = extension(root); config = s.collect.read(e / 'orchestration.json')
    manifest = Path(config['checkout']) / config['manifest_relative']
    amendment = Path(config['checkout']) / config['amendment_relative']
    setup, _ = load_plan(root)
    if (config.get('schema') != 'cloud32b-final360-finish-orchestration-v1' or
            config.get('package_sha256') != s.digest(manifest) or
            config.get('execution_amendment_sha256') != s.digest(amendment) or
            config['package_sha256'] != s.digest(Path(setup['manifest'])) or
            config['services_sha256'] != s.digest(e / 'services.json') or
            config['boundary_sha256'] != s.digest(e / 'boundary.json') or
            config['admission_sha256'] != s.digest(Path(config['admission_path']))):
        raise ValueError('immutable finish orchestration inputs changed')
    return config, manifest


class Remote:
    def __init__(self, root): self.root = root

    def observe(self, shard):
        program = """import json, subprocess, sys
from pathlib import Path
n=int(sys.argv[1]); assert 1<=n<=30
r=Path.home()/'cloud32b/evidence'; stem='direct-final-'+str(n)
p=r/(stem+'.status')
active=subprocess.run(['systemctl','is-active','--quiet','cloud32b-final360-shard-%03d.service'%n]).returncode==0
print(json.dumps(dict(status=int(p.read_text()) if p.exists() else None,
                     attempted=(r/(stem+'.log')).exists(),active=active)))
"""
        command = shlex.join(['python3', '-c', program, str(shard)])
        value = json.loads(subprocess.check_output(ssh_command(self.root) + [target(self.root), command], timeout=60))
        if (type(value.get('active')) is not bool or type(value.get('attempted')) is not bool or
                (value.get('status') is not None and type(value['status']) is not int)):
            raise ValueError('malformed remote status')
        return value

    def start(self, shard, config):
        command = ['sudo', '-n', 'systemd-run', '--unit=cloud32b-final360-shard-%03d' % shard,
                   '--uid=ubuntu', '--property=UMask=0077', '--setenv=HOME=/home/ubuntu',
                   '--setenv=STUDY_STAGE=final', '--setenv=STUDY_SHARD=' + str(shard),
                   '--setenv=PUBLISHED_ADMISSION_SHA256=' + config['admission_sha256'],
                   '/bin/bash', '/home/ubuntu/cloud32b/finish-checkout/' + DIRECTORY + '/controller/collect_remote.sh']
        subprocess.run(ssh_command(self.root) + [target(self.root), shlex.join(command)], check=True, timeout=60)

    def export(self, shard, label=None): return export(self.root, 'final', shard, label)

    def replay(self, shard, config):
        return replay_export(self.root, 'final', shard, Path(config['checkout']), config['manifest_relative'],
                             Path(config['model']), Path(config['server']), Path(config['vocabulary']), config['amendment_relative'])

    def publish(self, shard, manifest, amendment): return publish_advancement(self.root, shard, manifest, amendment)

    def publish_controls(self): controls.publish(self.root)


def known_prefix(root):
    """Only locally verified seals enter a pause, never guesses from a partial mirror."""
    for number in range(30, 0, -1):
        exported = root / f'export-final-{number:03d}'
        receipt = root / f'export-final-{number:03d}-receipt.json'
        if receipt.exists() and s.collect.read(receipt).get('byte_verified') is True:
            try: return prefix_seals(exported, number)
            except (ValueError, FileNotFoundError): pass
    return {}


def pause(root, config, manifest, reason, remote):
    path = controls.pause(root, manifest, config['assets_sha256'], known_prefix(root), reason)
    try: remote.publish_controls()
    except Exception as exc: log(root, 'pause-publication-pending', error=type(exc).__name__)
    log(root, 'scheduling-paused', pause=path.name, reason=reason, termination_authorized=False)
    return dict(status='paused', reason=reason, pause=path.name)


def publication_valid(root, shard):
    outputs = root / f'replay-final-{shard:03d}'; receipt = outputs / 'published.json'
    if not receipt.exists(): return False
    expected = s.collect.read(receipt).get('files')
    if (not isinstance(expected, dict) or not expected or
            any(Path(name).name != name or s.digest(outputs / name) != digest for name, digest in expected.items())):
        raise ValueError('published advancement changed')
    return True


def step(root, remote=None):
    """At most one new batch per call; reservation is durable before remote launch."""
    config, manifest = configuration(root)
    remote = remote or Remote(root)
    amendment = Path(config['checkout']) / config['amendment_relative']
    try:
        if not (extension(root) / 'transition-complete.json').exists():
            raise ValueError('ownership transition not complete')
        if not controls.verify_local(root, manifest, amendment, allow_behavior_boundary=True):
            remote.publish_controls()
            return dict(status='paused', reason='awaiting_exact_reviewed_resume')
        remote.publish_controls()
        services = s.collect.read(extension(root) / 'services.json')
        for shard in range(1, 31):
            if publication_valid(root, shard): continue
            attempt = root / f'batch-{shard:03d}-attempt.json'
            if not attempt.exists():
                if time.time() >= services['no_new_shard_after_unix']:
                    return pause(root, config, manifest, 'approved_no_new_batch_cutoff', remote)
                status = remote.observe(shard)
                if status['attempted'] or status['active'] or status['status'] is not None:
                    return pause(root, config, manifest, 'remote_attempt_without_local_reservation', remote)
                # No retry is permitted after this O_EXCL reservation, even if SSH fails.
                write_new(attempt, dict(shard=shard, package_sha256=config['package_sha256'],
                          admission_sha256=config['admission_sha256'], execution_amendment_sha256=config['execution_amendment_sha256'], reserved_unix=time.time()))
                remote.start(shard, config)
                write_new(root / f'batch-{shard:03d}-launched.json', dict(launch_command_returned=True))
                return dict(status='launched', shard=shard)
            reservation = s.collect.read(attempt)
            historical = config['historical_attempts'].get(attempt.name)
            if historical is not None:
                if s.digest(attempt) != historical: raise ValueError('historical attempt changed')
            elif (reservation.get('shard') != shard or reservation.get('package_sha256') != config['package_sha256'] or
                    reservation.get('admission_sha256') != config['admission_sha256'] or
                    reservation.get('execution_amendment_sha256') != config['execution_amendment_sha256']):
                raise ValueError('new batch reservation differs')
            status = remote.observe(shard)
            if status['active']: return dict(status='running', shard=shard)
            if status['status'] is None:
                return pause(root, config, manifest, 'uncertain_or_interrupted_batch_no_retry', remote)
            if status['status'] != 0:
                # Preserve the stable failed state if possible, then pause. Never restart it.
                if not (root / f'export-final-{shard:03d}').exists(): remote.export(shard)
                return pause(root, config, manifest, 'batch_failed_attempt_retained', remote)
            if not (root / f'export-final-{shard:03d}').exists(): remote.export(shard)
            outputs = root / f'replay-final-{shard:03d}'
            if not outputs.exists(): remote.replay(shard, config)
            health_path = outputs / f'advance-final-{shard:03d}-health.json'
            if not health_path.exists():
                return pause(root, config, manifest, 'native_replay_incomplete_no_automatic_retry', remote)
            health = s.collect.read(health_path)
            if health['status'] == 'review_required':
                log(root, 'behavioral-warning-retained', shard=shard, flags=health['flags'], scheduling_paused=False)
            remote.publish(shard, manifest, amendment)
            return dict(status='advanced', shard=shard)
        if not (root / 'export-final-complete').exists(): remote.export(30, 'final-complete')
        from completion import record_completion
        record_completion(root)
        return dict(status='complete', assigned=360, release_requires_explicit_approved_rule=True)
    except Exception as exc:
        return pause(root, config, manifest, 'technical_' + type(exc).__name__, remote)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    prep = sub.add_parser('prepare'); prep.add_argument('--root', type=Path, required=True)
    for name in ('checkout', 'model', 'server', 'vocabulary', 'admission'):
        prep.add_argument('--' + name, type=Path, required=True)
    for name in ('step', 'run'):
        p = sub.add_parser(name); p.add_argument('--root', type=Path, required=True)
    args = cli.parse_args(); root = args.root.resolve()
    if args.action == 'prepare':
        print(json.dumps(prepare(root, args.checkout, args.model, args.server, args.vocabulary, args.admission), indent=2)); return
    with (root / 'orchestration.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            value = step(root); log(root, 'orchestration', **value)
            if args.action == 'step' or value['status'] == 'complete': return
            if time.time() >= s.collect.read(extension(root) / 'services.json')['terminate_at_unix']: return
            time.sleep(30)


if __name__ == '__main__': main()
