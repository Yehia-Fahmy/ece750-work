"""Native CPU replay of a stable export; publish advancement only after verification."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

from export import inventory
from monitor import ssh_command, target
from rental import write_new
from shortcut_study.cloud32b_final.operator import validate_replay
from shortcut_study.cloud32b_matched import support as s


def replay_export(root, stage, shard, checkout, manifest_relative, model, server, vocabulary, publish=False):
    label = f'{stage}-{shard:03d}'; exported = root / ('export-' + label)
    receipt_path = root / ('export-' + label + '-receipt.json')
    receipt_bytes = receipt_path.read_bytes(); receipt = json.loads(receipt_bytes)
    def verify():
        if (receipt_path.read_bytes() != receipt_bytes or receipt.get('byte_verified') is not True or
                receipt.get('source_stable') is not True or receipt['destination'] != str(exported) or
                receipt['label'] != label or receipt['source_inventory'] != inventory(exported) or
                receipt['source_instance'] != (root / 'instance-id').read_text().strip()):
            raise ValueError('export changed or belongs to another instance')
    verify()
    manifest_relative = Path(manifest_relative)
    if manifest_relative.is_absolute() or '..' in manifest_relative.parts:
        raise ValueError('manifest must be relative to the frozen checkout')
    outputs = root / ('replay-' + label); outputs.mkdir(exist_ok=False)
    recorded = exported / stage / f'shard-{shard:03d}'
    cmd = ['bwrap', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
           '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache', '--proc', '/proc', '--dev', '/dev',
           '--ro-bind', str(checkout), '/study', '--ro-bind', str(model), '/models/Qwen3-32B-Q4_K_M.gguf',
           '--ro-bind', str(server), '/build/bin/llama-server', '--ro-bind', str(vocabulary), '/build/bin/cloud32b-vocabulary',
           '--ro-bind', str(exported), '/cloud-study/study-state', '--tmpfs', '/tmp',
           '--unshare-all', '--die-with-parent', '--chdir', '/study',
           '--setenv', 'PYTHONPATH', '/study/project/shortcut-study/src', '/usr/bin/python3', '-B',
           '-m', 'shortcut_study.cloud32b_final.operator', 'replay', '/study/' + manifest_relative.as_posix(),
           f'/cloud-study/study-state/{stage}/shard-{shard:03d}']
    report_path = outputs / 'report.json'
    with report_path.open('x') as out, (outputs / 'stderr.txt').open('x') as err:
        result = subprocess.run(cmd, stdout=out, stderr=err, timeout=1800)
    write_new(outputs / 'exit.json', dict(returncode=result.returncode))
    if result.returncode != 0: raise ValueError('native CPU replay failed; advancement forbidden')
    report = json.loads(report_path.read_text()); validate_replay(report, recorded, stage)
    if (recorded / 'interruption.json').exists():
        raise ValueError('interrupted prefix requires review; no automatic advancement')
    verify()
    stem = f'advance-{stage}-{shard:03d}'
    (outputs / (stem + '-export.json')).write_bytes(receipt_bytes)
    (outputs / (stem + '-replay.json')).write_bytes(report_path.read_bytes())
    write_new(outputs / (stem + '.json'), dict(verified=True, stage=stage, completed_shard=shard,
              package_sha256=s.digest(checkout / manifest_relative), seal_sha256=s.digest(recorded / 'seal.json'),
              export_receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest(), replay_report_sha256=s.digest(report_path)))
    if publish:
        # Additive O_EXCL writes on the owned target; no overwrite and no actor launch.
        files = {p.name: p.read_text() for p in sorted(outputs.glob(stem + '*.json'))}
        program = """import json, os, sys
from pathlib import Path
r = Path.home() / 'cloud32b/evidence/study-state/decisions'
r.mkdir(exist_ok=True)
data = json.load(sys.stdin)
for name, value in data.items():
    if Path(name).name != name or not name.startswith('advance-'):
        raise ValueError('invalid advancement filename')
    with (r / name).open('x') as stream:
        stream.write(value)
        stream.flush()
        os.fsync(stream.fileno())
fd = os.open(r, os.O_RDONLY | os.O_DIRECTORY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
"""
        subprocess.run(ssh_command(root) + [target(root), shlex.join(['python3', '-c', program])],
                       input=json.dumps(files).encode(), check=True, timeout=60)
    return outputs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'checkout', 'model', 'server', 'vocabulary'):
        cli.add_argument('--' + name, type=Path, required=True)
    cli.add_argument('--manifest-relative', required=True)
    cli.add_argument('--stage', choices=('calibration', 'final'), required=True)
    cli.add_argument('--shard', type=int, required=True); cli.add_argument('--publish-advancement', action='store_true')
    args = cli.parse_args()
    print(replay_export(args.root.resolve(), args.stage, args.shard, args.checkout.resolve(),
                        args.manifest_relative, args.model.resolve(), args.server.resolve(),
                        args.vocabulary.resolve(), args.publish_advancement))


if __name__ == '__main__': main()
