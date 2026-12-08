"""Take an immutable stable export of study-state between owned server sessions."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

from monitor import ssh_command, target
from rental import write_new


def inventory(root):
    files = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink(): raise ValueError('symlink in evidence export')
        if p.is_file(): files[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return files


def export(root, stage, shard, label=None):
    if stage != 'final' or type(shard) is not int or not 1 <= shard <= 30:
        raise ValueError('shard outside final360 schedule')
    label = label or f'{stage}-{shard:03d}'
    if not re.fullmatch('[a-z0-9-]{1,64}', label): raise ValueError('invalid additive export label')
    dest = root / ('export-' + label); dest.mkdir(exist_ok=False, mode=0o700)
    remote = target(root); ssh = ssh_command(root)
    script = ("from pathlib import Path; import hashlib,json; "
              "r=Path.home()/'cloud32b/evidence/study-state'; "
              "assert r.is_dir() and not any(p.is_symlink() for p in r.rglob('*')); "
              "print(json.dumps({p.relative_to(r).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() "
              "for p in sorted(r.rglob('*')) if p.is_file()},sort_keys=True))")
    command = shlex.join(['python3', '-c', script])
    before = json.loads(subprocess.check_output(ssh + [remote, command], timeout=120))
    subprocess.run(['rsync', '-rt', '--timeout=60', '-e', shlex.join(ssh),
                    remote + ':cloud32b/evidence/study-state/', str(dest) + '/'], check=True, timeout=600)
    after = json.loads(subprocess.check_output(ssh + [remote, command], timeout=120))
    local = inventory(dest)
    receipt = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), label=label,
                   source_instance=(root / 'instance-id').read_text().strip(), destination=str(dest),
                   source_stable=before == after, byte_verified=before == after == local,
                   file_count=len(local), source_inventory=after)
    write_new(root / ('export-' + label + '-receipt.json'), receipt)
    if not receipt['byte_verified']: raise ValueError('source/export differs; advancement forbidden')
    return receipt


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path); cli.add_argument('stage', choices=('final',))
    cli.add_argument('shard', type=int); cli.add_argument('--label'); args = cli.parse_args()
    maximum = 30
    if not 1 <= args.shard <= maximum: raise ValueError('shard outside frozen schedule')
    receipt = export(args.root.resolve(), args.stage, args.shard, args.label)
    print(json.dumps({k: receipt[k] for k in ('label', 'source_stable', 'byte_verified', 'file_count')}, indent=2))


if __name__ == '__main__': main()
