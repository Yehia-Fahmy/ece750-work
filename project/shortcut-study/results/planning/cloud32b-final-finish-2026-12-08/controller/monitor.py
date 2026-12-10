"""Read-only provider checks and additive WSL mirrors until release; never rents."""
import argparse
import ipaddress
import json
from pathlib import Path
import shlex
import subprocess
import time

from cloud_api import request
from rental import log


def ssh_command(root):
    return ['ssh', '-F', '/dev/null', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=' + str(root / 'known_hosts'),
            '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12', '-o', 'ServerAliveInterval=15',
            '-o', 'ServerAliveCountMax=3', '-i', str(Path.home() / '.config/shortcut-study/lambda-wsl-ed25519')]


def target(root):
    ip = str(ipaddress.IPv4Address((root / 'gpu-ip').read_text().strip()))
    iid = (root / 'instance-id').read_text().strip()
    matches = [i for i in request('instances') if i['id'] == iid]
    if len(matches) != 1 or matches[0].get('ip') != ip:
        raise RuntimeError('provider identity/IP and authenticated SSH destination disagree')
    return 'ubuntu@' + ip


def snapshot(root):
    if not (root / 'instance-id').exists():
        return dict(status='awaiting-instance-id'), (root / 'stop').exists()
    iid = (root / 'instance-id').read_text().strip()
    matches = [i for i in request('instances') if i['id'] == iid]
    if not matches:
        return dict(status='absent', instance_id=iid), True
    instance = matches[0]
    row = {k: instance.get(k) for k in ('id', 'name', 'status', 'first_healthy')}
    if instance['status'] == 'terminated': return row, True
    if (root / 'known_hosts').is_file() and (root / 'gpu-ip').is_file():
        destination = root / 'mirror'; destination.mkdir(exist_ok=True, mode=0o700)
        result = subprocess.run(['rsync', '-rt', '--partial', '--timeout=30',
                                 '-e', shlex.join(ssh_command(root)),
                                 target(root) + ':cloud32b/evidence/', str(destination) + '/'],
                                capture_output=True, timeout=90)
        row['mirror_exit_code'] = result.returncode
        if result.returncode == 0:
            # Reporting is advisory. Missing/partial mirrors and report errors never pause collection.
            try:
                import progress
                row['progress'] = progress.provisional(root)
            except Exception as exc:
                row['progress_reporting_error'] = type(exc).__name__
    return row, False


def main():
    cli = argparse.ArgumentParser(description=__doc__); cli.add_argument('root', type=Path)
    root = cli.parse_args().root.resolve()
    until = json.loads((root / 'finish-20261208/services.json').read_text())['release_by_unix'] + 7200
    while time.time() < until:
        try: row, done = snapshot(root)
        except Exception as exc: row, done = dict(error=type(exc).__name__), False
        # Complete local replay can arrive just before approved provider release.
        # Emit its final milestones even when there is no longer a remote mirror.
        try:
            import progress
            row['verified_progress'] = progress.verified(root)
        except Exception as exc:
            row['verified_progress_reporting_error'] = type(exc).__name__
        log(root, 'monitor', **row)
        if done: return
        time.sleep(20)
    log(root, 'monitor-window-exhausted')


if __name__ == '__main__': main()
