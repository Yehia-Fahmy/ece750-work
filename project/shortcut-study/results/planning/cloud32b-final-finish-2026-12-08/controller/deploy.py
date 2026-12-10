"""Add only a separately named pinned source clone; do not touch running actors or assets."""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess

from monitor import ssh_command, target
from shortcut_study.cloud32b_matched import support as s


def deploy(root, bundle, revision):
    if not re.fullmatch('[0-9a-f]{40}', revision) or bundle.name != 'finish-source.bundle':
        raise ValueError('exact committed revision and additive finish-source.bundle required')
    ssh = ssh_command(root); remote = target(root)
    # --ignore-existing prevents replacement of uncertain earlier upload; hash check below detects partial upload.
    subprocess.run(['rsync','-rt','--ignore-existing','--timeout=60','-e',shlex.join(ssh),
                    str(bundle),remote+':cloud32b/'],check=True,timeout=1200)
    program = r'''from pathlib import Path
import hashlib,json,subprocess,sys
r=Path.home()/'cloud32b'; digest,revision=sys.argv[1:]
assert hashlib.sha256((r/'finish-source.bundle').read_bytes()).hexdigest()==digest
assert not (r/'finish-checkout').exists()
subprocess.run(['git','clone','--no-checkout',str(r/'finish-source.bundle'),str(r/'finish-checkout')],check=True)
subprocess.run(['git','-C',str(r/'finish-checkout'),'checkout','--detach',revision],check=True)
with (r/'evidence/finish-deployed-source.json').open('x') as stream:
    json.dump(dict(source_commit=revision,bundle_sha256=digest,checkout=str(r/'finish-checkout')),stream)
'''
    subprocess.run(ssh+[remote,shlex.join(['python3','-c',program,s.digest(bundle),revision])],check=True,timeout=240)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root',type=Path,required=True);cli.add_argument('--bundle',type=Path,required=True)
    cli.add_argument('--revision',required=True);args=cli.parse_args()
    deploy(args.root.resolve(),args.bundle.resolve(),args.revision)
