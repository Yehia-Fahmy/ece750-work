"""One bounded rental; anomaly pauses never grant termination permission."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import time
import uuid

from cloud_api import request
from shortcut_study.cloud32b_final360_auto import package, runtime
from shortcut_study.cloud32b_matched import support as s


def sync_directory(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2); stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    sync_directory(path.parent)


def private_root(root):
    root = Path(root).resolve(); root.mkdir(parents=True, exist_ok=True, mode=0o700)
    info = root.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError('owner-only controller directory required')
    return root


def log(root, event, **data):
    row = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), event=event, **data)
    with (root / 'rental-events.jsonl').open('a') as stream:
        stream.write(json.dumps(row) + '\n'); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(row), flush=True)


def load_plan(root):
    launch = s.collect.read(root / 'launch.json')
    package.verify(Path(launch['manifest']))
    plan = runtime.approved_budget(Path(launch['approval']), launch['approval_sha256'],
                                   Path(launch['manifest']), Path(launch['budget']), launch['phase'])
    services = s.collect.read(root / 'services.json')
    expected = dict(phase=launch['phase'], package_sha256=s.digest(Path(launch['manifest'])),
                    budget_sha256=s.digest(Path(launch['budget'])), spend_approval_sha256=launch['approval_sha256'],
                    budget_usd=plan['approved_usd'])
    if any(services.get(k) != v for k, v in expected.items()):
        raise ValueError('controller services differ from explicit approved phase')
    start = services.get('controller_start_unix')
    if not runtime.finite(start) or start > time.time():
        raise ValueError('invalid absolute controller start')
    for target, duration in (('no_new_shard_after_unix', 'no_new_shard_after_seconds'),
                             ('terminate_at_unix', 'terminate_after_seconds'),
                             ('release_by_unix', 'release_after_seconds')):
        if services.get(target) != start + plan[duration]:
            raise ValueError('controller deadline drift from approved budget')
    if services.get('keeper_until_unix') != services['release_by_unix'] + 14400:
        raise ValueError('keeper deadline differs from controller budget')
    return launch, plan


def check_keeper(root, services):
    path = root / 'keeper' / 'keepalive.json'
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    stamp = datetime.datetime.fromisoformat(value['utc'].replace('Z', '+00:00')).timestamp()
    until = datetime.datetime.fromisoformat(value['until_utc'].replace('Z', '+00:00')).timestamp()
    if (value.get('status') != 'running' or value.get('temporary_sleep_inhibitor') is not True or
            not 0 <= time.time() - stamp <= 60 or until < services['keeper_until_unix'] - 1 or
            value.get('phase') != services['phase'] or value.get('package_sha256') != services['package_sha256'] or
            any(type(value.get(k)) is not int or value[k] <= 0 for k in ('windows_pid', 'wsl_client_pid'))):
        raise ValueError('fresh Windows sleep inhibitor and WSL keeper required before spending')
    return value


def release_plan(root):
    """Validate retained spending authority, without depending on scientific sources."""
    index = s.collect.read(root / 'release-authority.json')
    directory = root / 'release-authority'
    expected = {'manifest.json', 'budget.json', 'approval.json', 'services.json'}
    if (index.get('schema') != 'cloud32b-final360-release-authority-v1' or
            set(index.get('files', {})) != expected or
            any((directory / name).is_symlink() or s.digest(directory / name) != digest
                for name, digest in index['files'].items())):
        raise ValueError('retained release authority changed')
    services = s.collect.read(directory / 'services.json')
    plan = runtime.approved_budget(directory / 'approval.json', index['files']['approval.json'],
                                   directory / 'manifest.json', directory / 'budget.json', 'final')
    if (services.get('package_sha256') != index['files']['manifest.json'] or
            services.get('spend_approval_sha256') != index['files']['approval.json'] or
            services.get('budget_sha256') != index['files']['budget.json'] or
            not runtime.finite(services.get('controller_start_unix'))):
        raise ValueError('retained cutoff authority differs from approved spending')
    for target, duration in (('no_new_shard_after_unix', 'no_new_shard_after_seconds'),
                             ('terminate_at_unix', 'terminate_after_seconds'),
                             ('release_by_unix', 'release_after_seconds')):
        if services.get(target) != services['controller_start_unix'] + plan[duration]:
            raise ValueError('retained cutoff authority deadline drift')
    return services, plan


def release_permission(root):
    """Read explicit authority each time; a stop marker or service exit is not authority."""
    services, plan = release_plan(root)
    if time.time() >= services['terminate_at_unix']:
        return 'approved_budget_cutoff'
    manual = root / 'termination-approval.json'
    if manual.exists():
        value = s.collect.read(manual)
        expected = dict(schema='cloud32b-final360-termination-v1', approved=True,
                        package_sha256=services['package_sha256'],
                        services_sha256=s.digest(root / 'release-authority/services.json'),
                        reservation_sha256=s.digest(root / 'rental.json'))
        if (any(type(value.get(k)) is not type(v) or value[k] != v for k, v in expected.items()) or
                not isinstance(value.get('user_approval_evidence'), str) or
                not value['user_approval_evidence'].strip()):
            raise ValueError('explicit termination approval does not bind this reservation')
        return 'explicit_user_termination'
    completion = root / 'completion.json'
    if completion.exists() and plan.get('release_on_verified_completion_approved') is True:
        from completion import verify_completion
        verify_completion(root, s.collect.read(completion))
        return 'approved_verified_completion'
    return None


def release(root, iid):
    reason = release_permission(root)
    if reason is None:
        raise ValueError('termination requires user approval or explicitly approved cutoff/completion')
    reservation = s.collect.read(root / 'rental.json')
    services, _plan = release_plan(root)
    if (not reservation.get('name', '').startswith('cloud32b-final360-final-') or
            reservation.get('package_sha256') != services['package_sha256'] or
            reservation.get('terminate_at_unix') != services['terminate_at_unix']):
        raise ValueError('reservation differs from retained release authority')
    if (root / 'instance-id').exists() and (root / 'instance-id').read_text().strip() != iid:
        raise ValueError('release cannot address another instance')
    log(root, 'release-authorized', reason=reason)
    # Cleanup retries do not have a collection deadline: continue until released.
    while True:
        try:
            matches = [i for i in request('instances') if i['id'] == iid]
            if not matches or matches[0]['status'] == 'terminated':
                log(root, 'release-confirmed', id=iid,
                    provider_state=matches[0]['status'] if matches else 'absent from inventory')
                return
            if matches[0].get('name') != reservation['name']:
                raise ValueError('provider identity differs from owned reservation')
            if matches[0]['status'] != 'terminating':
                response = request('instance-operations/terminate', {'instance_ids': [iid]})
                log(root, 'terminate-response', ids=[i['id'] for i in response['terminated_instances']])
        except ValueError:
            raise
        except Exception as exc:
            log(root, 'termination-retry', error=type(exc).__name__)
        time.sleep(10)


def launch(root):
    if (root / 'rental.json').exists() or (root / 'stop').exists():
        raise ValueError('existing attempt or stop request; duplicate launch refused')
    setup, plan = load_plan(root)
    services = s.collect.read(root / 'services.json')
    check_keeper(root, services)
    attempted = s.collect.read(root / 'start-attempt.json')
    if attempted.get('services_sha256') != s.digest(root / 'services.json'):
        raise ValueError('controller services changed after cleanup was armed')
    deadline = services['terminate_at_unix']
    if time.time() >= services['no_new_shard_after_unix']:
        raise ValueError('controller cutoff already reached')
    budget_document = s.collect.read(Path(setup['budget']))
    if (budget_document.get('instance_type') != 'gpu_1x_a6000' or
            budget_document.get('region') != 'us-south-2' or budget_document.get('allocations') != 1 or
            budget_document.get('persistent_filesystems') != 0):
        raise ValueError('approved provider configuration differs from bounded launch')
    if request('instances') or request('file-systems'):
        raise ValueError('nonempty account inventory; review before allocation')
    public = (Path.home() / '.config/shortcut-study/lambda-wsl-ed25519.pub').read_text().split()[:2]
    keys = [k for k in request('ssh-keys') if k['name'] == 'shortcut-study-wsl']
    if len(keys) != 1 or keys[0]['public_key'].split()[:2] != public:
        raise ValueError('registered WSL SSH key mismatch')
    sku = request('instance-types')['gpu_1x_a6000']
    if (sku['instance_type']['price_cents_per_hour'] != round(100 * plan['rate_usd_per_hour']) or
            not any(r['name'] == 'us-south-2' for r in sku['regions_with_capacity_available'])):
        raise ValueError('approved GPU price or region unavailable')
    def can_allocate():
        if (root / 'stop').exists() or time.time() >= services['no_new_shard_after_unix']:
            raise ValueError('stop or allocation cutoff reached during preflight')
        check_keeper(root, services)
        subprocess.run(['systemctl', '--user', 'is-active', '--quiet', services['cleanup_timer']], check=True, timeout=15)
    can_allocate()
    name = 'cloud32b-final360-' + setup['phase'] + '-' + uuid.uuid4().hex[:12]
    write_new(root / 'rental.json', dict(name=name, phase=setup['phase'],
              package_sha256=s.digest(Path(setup['manifest'])), earliest_launch_unix=time.time(),
              terminate_at_unix=deadline, release_by_unix=services['release_by_unix']))
    log(root, 'launch-reserved', name=name, terminate_at_unix=deadline)
    iid = None
    try:
        body = dict(region_name='us-south-2', instance_type_name='gpu_1x_a6000',
                    ssh_key_names=['shortcut-study-wsl'], file_system_names=[], quantity=1, name=name,
                    user_data='#cloud-config\nruncmd:\n  - [cp, /etc/ssh/ssh_host_ed25519_key.pub, /home/ubuntu/cloud32b-host.pub]\n')
        can_allocate()
        try:
            ids = request('instance-operations/launch', body)['instance_ids']
            if len(ids) != 1: raise RuntimeError('unexpected launch response')
            iid = ids[0]
        except Exception as exc:
            log(root, 'launch-result-uncertain', error=type(exc).__name__)
            for _ in range(120):
                time.sleep(5)
                try: matches = [i for i in request('instances') if i.get('name') == name]
                except Exception: continue
                if len(matches) == 1:
                    iid = matches[0]['id']; break
            if iid is None: raise RuntimeError('uncertain allocation; cleanup timer retains reservation identity')
        with (root / 'instance-id').open('x') as stream:
            stream.write(iid); stream.flush(); os.fsync(stream.fileno())
        sync_directory(root); log(root, 'allocated', id=iid)
        while release_permission(root) is None:
            time.sleep(min(3, max(0, deadline - time.time())))
    finally:
        # Exceptions, signals and service stops do not silently terminate paid compute.
        # The separately armed budget timer remains responsible for its approved cutoff.
        if iid is not None:
            if release_permission(root) is not None:
                release(root, iid)
            else:
                log(root, 'controller-exited-awaiting-authorized-release')


def recover(root):
    if release_permission(root) is None:
        raise ValueError('recovery cannot terminate before explicit approval or approved cutoff')
    (root / 'stop').touch(); sync_directory(root)
    if not (root / 'rental.json').exists():
        log(root, 'recovery-no-reservation'); return
    reservation = s.collect.read(root / 'rental.json'); name = reservation['name']
    if not name.startswith('cloud32b-final360-'):
        raise ValueError('unrecognized reservation')
    # An uncertain launch may appear late; keep checking through its bounded launch window.
    until = reservation['earliest_launch_unix'] + 660
    while True:
        try:
            matches = [i for i in request('instances') if i.get('name') == name]
            if len(matches) > 1: raise ValueError('ambiguous instance identity')
            if matches:
                iid = matches[0]['id']
                if (root / 'instance-id').exists() and (root / 'instance-id').read_text() != iid:
                    raise ValueError('recorded instance identity differs')
                release(root, iid); return
            if (root / 'instance-id').exists() or time.time() >= until:
                log(root, 'recovery-no-owned-instance', name=name); return
        except ValueError:
            raise
        except Exception as exc:
            log(root, 'recovery-retry', error=type(exc).__name__)
        time.sleep(10)


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('launch', 'recover')); cli.add_argument('root', type=Path)
    args = cli.parse_args(); root = private_root(args.root)
    if args.action == 'recover': recover(root); return
    with (root / 'launch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        def interrupted(signum, _frame):
            log(root, 'controller-signal', signal=signum, termination_authorized=False)
            raise SystemExit(128 + signum)
        signal.signal(signal.SIGTERM, interrupted)
        signal.signal(signal.SIGINT, interrupted)
        launch(root)


if __name__ == '__main__': main()
