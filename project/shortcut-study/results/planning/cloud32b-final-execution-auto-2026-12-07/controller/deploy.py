"""Copy pinned nonsecret assets to the authenticated owned instance and start setup."""
import argparse
from pathlib import Path
import re
import shlex
import subprocess

from monitor import ssh_command, target
from shortcut_study.cloud32b_matched import support as s


def deploy(root, bundle, revision, server, archive, vocabulary):
    if not re.fullmatch('[0-9a-f]{40}', revision): raise ValueError('exact committed execution revision required')
    pins = {server: 'd3911fcbec4dededf7ef2eddc2034bca375dda91208fedba59d34c6fcfc6053c',
            archive: '1e1ce0af1a764d05ff3cf74929b78758a9c785779e3628b55e02d10a896ccf63',
            vocabulary: '230b99f218ab04b0db7851eaddd0ff28564785b6bdb91d319e3f48ce138cc610'}
    if any(s.digest(path) != digest for path, digest in pins.items()):
        raise ValueError('local pinned runtime asset differs')
    if (bundle.name, server.name, archive.name, vocabulary.name) != ('source.bundle', 'llama-server', 'thin-oci.tar.gz', 'cloud32b-vocabulary'):
        raise ValueError('deployment asset filenames differ')
    ssh = ssh_command(root); remote = target(root)
    subprocess.run(ssh + [remote, 'mkdir -m 700 -p "$HOME/cloud32b/evidence"'], check=True)
    subprocess.run(['rsync', '-rt', '--timeout=60', '-e', shlex.join(ssh),
                    *(str(p) for p in (bundle, server, archive, vocabulary)), remote + ':cloud32b/'], check=True, timeout=1200)
    program = r'''from pathlib import Path
import hashlib, json, os, subprocess, sys
r = Path.home() / 'cloud32b'
bundle_sha, revision = sys.argv[1:]
assert hashlib.sha256((r/'source.bundle').read_bytes()).hexdigest() == bundle_sha
assert not (r/'checkout').exists()
subprocess.run(['git','clone','--no-checkout',str(r/'source.bundle'),str(r/'checkout')],check=True)
subprocess.run(['git','-C',str(r/'checkout'),'checkout','--detach',revision],check=True)
for name in ('llama-server','cloud32b-vocabulary'): (r/name).chmod(0o755)
(r/'evidence/source-revision.txt').write_text(revision+'\n')
with (r/'evidence/deployed-inputs.json').open('x') as f:
    json.dump({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (r/'source.bundle',r/'llama-server',r/'thin-oci.tar.gz',r/'cloud32b-vocabulary')},f)
'''
    subprocess.run(ssh + [remote, shlex.join(['python3', '-c', program, s.digest(bundle), revision])], check=True, timeout=180)
    command = ['sudo', '-n', 'systemd-run', '--unit=cloud32b-final360-setup', '--uid=ubuntu',
               '--property=RuntimeMaxSec=2400', '--setenv=HOME=/home/ubuntu', '--setenv=FROZEN_SOURCE_REVISION=' + revision,
               '/bin/bash', '/home/ubuntu/cloud32b/checkout/project/shortcut-study/results/planning/cloud32b-final-execution-auto-2026-12-07/controller/prepare_remote.sh']
    subprocess.run(ssh + [remote, shlex.join(command)], check=True, timeout=60)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'bundle', 'server', 'archive', 'vocabulary'): cli.add_argument('--' + name, type=Path, required=True)
    cli.add_argument('--revision', required=True); args = cli.parse_args()
    deploy(args.root.resolve(), args.bundle.resolve(), args.revision,
           args.server.resolve(), args.archive.resolve(), args.vocabulary.resolve())


if __name__ == '__main__': main()
