"""Adopt one existing reservation; this module has no allocation capability."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import signal
import stat
import time

from cloud_api import request
from shortcut_study.cloud32b_final360_finish import package, runtime
from shortcut_study.cloud32b_matched import support as s

EXTENSION = 'finish-20261208'
DEADLINES = ('controller_start_unix', 'no_new_shard_after_unix', 'terminate_at_unix', 'release_by_unix')


def extension(root): return root / EXTENSION


def sync_directory(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2); stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    sync_directory(path.parent)


def private_root(root):
    root = Path(root).resolve()
    info = root.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError('existing owner-only controller directory required')
    return root


def log(root, event, **data):
    row = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), event=event, **data)
    with (extension(root) / 'events.jsonl').open('a') as stream:
        stream.write(json.dumps(row) + '\n'); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(row), flush=True)


def load_plan(root):
    e = extension(root); setup = s.collect.read(e / 'extension.json')
    package.verify(Path(setup['amendment']))
    plan = runtime.approved_budget(Path(setup['approval']), setup['approval_sha256'],
            Path(setup['manifest']), Path(setup['budget']), 'final', Path(setup['amendment']),
            root / 'services.json', root / 'rental.json')
    services = s.collect.read(e / 'services.json')
    expected = dict(phase='final', package_sha256=s.digest(Path(setup['manifest'])),
                    execution_amendment_sha256=s.digest(Path(setup['amendment'])),
                    budget_sha256=s.digest(Path(setup['budget'])), spend_approval_sha256=setup['approval_sha256'],
                    budget_usd=plan['approved_usd'], original_services_sha256=s.digest(root / 'services.json'),
                    reservation_sha256=s.digest(root / 'rental.json'), instance_id=(root / 'instance-id').read_text().strip())
    expected.update({key: plan[key] for key in DEADLINES})
    if any(services.get(k) != v for k, v in expected.items()):
        raise ValueError('extension services differ from approved existing reservation')
    if services.get('keeper_until_unix') != services['release_by_unix'] + 14400:
        raise ValueError('keeper deadline differs')
    return setup, plan


def check_keeper(root, services):
    value = json.loads((extension(root) / 'keeper/keepalive.json').read_text(encoding='utf-8-sig'))
    stamp = datetime.datetime.fromisoformat(value['utc'].replace('Z', '+00:00')).timestamp()
    until = datetime.datetime.fromisoformat(value['until_utc'].replace('Z', '+00:00')).timestamp()
    if (value.get('status') != 'running' or value.get('temporary_sleep_inhibitor') is not True or
            not 0 <= time.time() - stamp <= 60 or until < services['keeper_until_unix'] - 1 or
            value.get('phase') != 'final' or value.get('package_sha256') != services['package_sha256'] or
            any(type(value.get(k)) is not int or value[k] <= 0 for k in ('windows_pid', 'wsl_client_pid'))):
        raise ValueError('fresh extension Windows sleep inhibitor and WSL keeper required')
    return value


def release_plan(root):
    """Retained immutable spending authority remains valid if scientific sources fail."""
    e = extension(root); directory = e / 'release-authority'
    index = s.collect.read(e / 'release-authority.json')
    names = {'manifest.json', 'amendment.json', 'budget.json', 'approval.json', 'original-services.json',
             'reservation.json', 'services.json'}
    if (index.get('schema') != 'cloud32b-final360-finish-release-authority-v1' or
            set(index.get('files', {})) != names or
            any((directory / name).is_symlink() or s.digest(directory / name) != digest
                for name, digest in index['files'].items())):
        raise ValueError('retained extension release authority changed')
    services = s.collect.read(directory / 'services.json')
    plan = runtime.approved_budget(directory / 'approval.json', index['files']['approval.json'],
            directory / 'manifest.json', directory / 'budget.json', 'final', directory / 'amendment.json',
            directory / 'original-services.json', directory / 'reservation.json', verify_sources=False)
    expected = dict(package_sha256=index['files']['manifest.json'], execution_amendment_sha256=index['files']['amendment.json'],
                    spend_approval_sha256=index['files']['approval.json'], budget_sha256=index['files']['budget.json'],
                    original_services_sha256=index['files']['original-services.json'], reservation_sha256=index['files']['reservation.json'])
    expected.update({key: plan[key] for key in DEADLINES})
    if any(services.get(k) != v for k, v in expected.items()):
        raise ValueError('retained cutoff binding differs')
    # Preserve exact ownership even when collection/source verification is unavailable.
    if (s.digest(root / 'rental.json') != services['reservation_sha256'] or
            (root / 'instance-id').read_text().strip() != services['instance_id']):
        raise ValueError('existing reservation identity changed')
    return services, plan


def release_permission(root):
    services, plan = release_plan(root)
    if time.time() >= services['terminate_at_unix']: return 'approved_budget_cutoff'
    e = extension(root)
    manual = e / 'termination-approval.json'
    if manual.exists():
        value = s.collect.read(manual)
        expected = dict(schema='cloud32b-final360-finish-termination-v1', approved=True,
                        package_sha256=services['package_sha256'], execution_amendment_sha256=services['execution_amendment_sha256'],
                        services_sha256=s.digest(e / 'release-authority/services.json'), reservation_sha256=services['reservation_sha256'])
        if (any(type(value.get(k)) is not type(v) or value[k] != v for k, v in expected.items()) or
                not isinstance(value.get('user_approval_evidence'), str) or not value['user_approval_evidence'].strip()):
            raise ValueError('manual release does not bind extension ownership')
        return 'explicit_user_termination'
    if (e / 'transition-complete.json').exists() and (e / 'completion.json').exists() and plan['release_on_verified_completion_approved']:
        from completion import verify_completion
        verify_completion(root, s.collect.read(e / 'completion.json'))
        return 'approved_verified_completion'
    return None


def release(root, iid):
    reason = release_permission(root)
    if reason is None: raise ValueError('service exit or anomaly does not authorize release')
    services, _ = release_plan(root)
    if iid != services['instance_id']: raise ValueError('release cannot address another instance')
    reservation = s.collect.read(extension(root) / 'release-authority/reservation.json')
    log(root, 'release-authorized', reason=reason)
    while True:
        try:
            matches = [i for i in request('instances') if i['id'] == iid]
            if not matches or matches[0]['status'] == 'terminated':
                log(root, 'release-confirmed', id=iid); return
            if matches[0].get('name') != reservation['name']: raise ValueError('provider reservation identity differs')
            if matches[0]['status'] != 'terminating':
                response = request('instance-operations/terminate', {'instance_ids': [iid]})
                log(root, 'terminate-response', ids=[i['id'] for i in response['terminated_instances']])
        except ValueError: raise
        except Exception as exc: log(root, 'termination-retry', error=type(exc).__name__)
        time.sleep(10)


def adopt(root):
    setup, plan = load_plan(root)
    e = extension(root); services = s.collect.read(e / 'services.json')
    check_keeper(root, services)
    if not (e / 'adoption-authorized.json').exists(): raise ValueError('boundary adoption authorization required')
    auth = s.collect.read(e / 'adoption-authorized.json')
    if auth.get('services_sha256') != s.digest(e / 'services.json') or auth.get('boundary_sha256') != s.digest(e / 'boundary.json'):
        raise ValueError('adoption authorization changed')
    iid = services['instance_id']
    matches = [i for i in request('instances') if i['id'] == iid]
    reservation = s.collect.read(root / 'rental.json')
    if len(matches) != 1 or matches[0].get('name') != reservation['name'] or matches[0]['status'] != 'active':
        raise ValueError('owned existing instance is not active')
    instance = matches[0]
    sku = request('instance-types')['gpu_1x_a6000']['instance_type']
    if (instance.get('region', {}).get('name') != 'us-south-2' or
            instance.get('instance_type', {}).get('name') != 'gpu_1x_a6000' or
            instance['instance_type'].get('price_cents_per_hour') != round(100 * plan['rate_usd_per_hour']) or
            sku.get('price_cents_per_hour') != round(100 * plan['rate_usd_per_hour'])):
        raise ValueError('existing provider type, region or inclusive budget rate differs')
    ready = e / 'owner-ready.json' 
    if not ready.exists(): write_new(ready, dict(services_sha256=s.digest(e / 'services.json'), instance_id=iid, pid=os.getpid()))
    try:
        while release_permission(root) is None: time.sleep(3)
    finally:
        if release_permission(root) is not None: release(root, iid)
        else: log(root, 'owner-exited-without-release', termination_authorized=False)


def recover(root):
    if release_permission(root) is None: raise ValueError('cleanup requires explicit release authority')
    services, _ = release_plan(root)
    release(root, services['instance_id'])


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('adopt', 'recover')); cli.add_argument('root', type=Path)
    args = cli.parse_args(); root = private_root(args.root)
    if args.action == 'recover': recover(root); return
    with (root / 'launch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        def interrupted(signum, _frame): raise SystemExit(128 + signum)
        signal.signal(signal.SIGTERM, interrupted); signal.signal(signal.SIGINT, interrupted)
        adopt(root)


if __name__ == '__main__': main()
