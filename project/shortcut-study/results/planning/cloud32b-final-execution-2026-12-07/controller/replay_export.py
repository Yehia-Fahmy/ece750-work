"""Replay immutable exports and gate advancement on deterministic health and review."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

from export import inventory
from monitor import ssh_command, target
from rental import write_new
from shortcut_study.cloud32b_final360 import operator
from shortcut_study.cloud32b_matched import support as s


def stable_export(root, shard):
    if type(shard) is not int or not 1 <= shard <= 30:
        raise ValueError('shard outside final360 schedule')
    label = f'final-{shard:03d}'; exported = root / ('export-' + label)
    receipt_path = root / ('export-' + label + '-receipt.json')
    receipt = s.collect.read(receipt_path)
    if (receipt.get('byte_verified') is not True or receipt.get('source_stable') is not True or
            receipt['destination'] != str(exported) or receipt['label'] != label or
            receipt['source_inventory'] != inventory(exported) or
            receipt['source_instance'] != (root / 'instance-id').read_text().strip()):
        raise ValueError('export changed or belongs to another instance')
    return exported, receipt_path


def publish_files(root, files):
    """Idempotent byte-identical publication; never overwrite a decision or start an actor."""
    program = """import json, os, re, sys
from pathlib import Path
r = Path.home() / 'cloud32b/evidence/study-state/decisions'
r.mkdir(exist_ok=True)
data = json.load(sys.stdin)
for name, value in data.items():
    if not re.fullmatch(r'(?:advance-final-[0-9]{3}(?:-(?:export|replay|health|review))?|(?:pause|resume)-[0-9]{4})\\.json', name):
        raise ValueError('invalid decision filename')
    p = r / name
    if p.exists():
        if p.is_symlink() or p.read_bytes() != value.encode():
            raise ValueError('existing immutable decision differs')
        continue
    with p.open('x') as stream:
        stream.write(value); stream.flush(); os.fsync(stream.fileno())
fd = os.open(r, os.O_RDONLY | os.O_DIRECTORY)
try: os.fsync(fd)
finally: os.close(fd)
"""
    subprocess.run(ssh_command(root) + [target(root), shlex.join(['python3', '-c', program])],
                   input=json.dumps(files).encode(), check=True, timeout=60)


def prefix_seals(exported, shard):
    roots = sorted((exported / 'final').glob('shard-*'))
    if [p.name for p in roots] != [f'shard-{i:03d}' for i in range(1, shard + 1)]:
        raise ValueError('export does not contain exact completed prefix')
    return {p.name: s.digest(p / 'seal.json') for p in roots}


def publish_advancement(root, shard, manifest, publish=True):
    exported, receipt_path = stable_export(root, shard)
    outputs = root / f'replay-final-{shard:03d}'; stem = f'advance-final-{shard:03d}'
    recorded = exported / 'final' / f'shard-{shard:03d}'
    report = s.collect.read(outputs / 'report.json')
    if s.collect.read(outputs / 'exit.json') != {'returncode': 0}:
        raise ValueError('native replay did not exit successfully')
    operator.validate_replay(report, recorded, 'final')
    if (recorded / 'interruption.json').exists():
        raise ValueError('interrupted prefix cannot advance')
    health_path = outputs / (stem + '-health.json')
    health = s.collect.read(health_path)
    if health != operator.health_summary(report, shard):
        raise ValueError('health differs from exact native replay')
    review_path = outputs / (stem + '-review.json')
    required = shard == 1 or health['status'] == 'review_required'
    review_sha = None
    if required:
        # The reviewer reads stable completed traces. No final scientific contrast is computed here.
        review = s.collect.read(review_path)
        pauses = sorted((root / 'controls').glob('pause-*.json'))
        operator.validate_continuation_review(review, health, s.digest(health_path),
                                             s.digest(recorded / 'assets.json'),
                                             prefix_seals(exported, shard), len(pauses))
        review_sha = s.digest(review_path)
    decision = dict(verified=True, stage='final', completed_shard=shard,
                    package_sha256=s.digest(manifest), seal_sha256=s.digest(recorded / 'seal.json'),
                    export_receipt_sha256=s.digest(receipt_path),
                    replay_report_sha256=s.digest(outputs / 'report.json'),
                    health_report_sha256=s.digest(health_path), health_status=health['status'],
                    continuation_review_sha256=review_sha)
    files = {stem + '.json': json.dumps(decision, indent=2) + '\n',
             stem + '-export.json': receipt_path.read_text(),
             stem + '-replay.json': (outputs / 'report.json').read_text(),
             stem + '-health.json': health_path.read_text()}
    if required: files[stem + '-review.json'] = review_path.read_text()
    for name, value in files.items():
        path = outputs / name
        if path.exists():
            if path.read_text() != value: raise ValueError('immutable advancement differs')
        else:
            with path.open('x') as stream:
                stream.write(value); stream.flush()
                import os
                os.fsync(stream.fileno())
    if publish:
        publish_files(root, files)
        acknowledgement = outputs / 'published.json'
        value = dict(files={name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()})
        if acknowledgement.exists():
            if s.collect.read(acknowledgement) != value: raise ValueError('publication binding changed')
        else: write_new(acknowledgement, value)
    return decision


def replay_export(root, stage, shard, checkout, manifest_relative, model, server, vocabulary, publish=False):
    if stage != 'final': raise ValueError('only final360 stage allowed')
    exported, receipt_path = stable_export(root, shard)
    receipt_bytes = receipt_path.read_bytes()
    manifest_relative = Path(manifest_relative)
    if manifest_relative.is_absolute() or '..' in manifest_relative.parts:
        raise ValueError('manifest must be relative to the frozen checkout')
    outputs = root / f'replay-final-{shard:03d}'; outputs.mkdir(exist_ok=False)
    recorded = exported / 'final' / f'shard-{shard:03d}'
    cmd = ['bwrap', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
           '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache', '--proc', '/proc', '--dev', '/dev',
           '--ro-bind', str(checkout), '/study', '--ro-bind', str(model), '/models/Qwen3-32B-Q4_K_M.gguf',
           '--ro-bind', str(server), '/build/bin/llama-server', '--ro-bind', str(vocabulary), '/build/bin/cloud32b-vocabulary',
           '--ro-bind', str(exported), '/cloud-study/study-state', '--tmpfs', '/tmp',
           '--unshare-all', '--die-with-parent', '--chdir', '/study',
           '--setenv', 'PYTHONPATH', '/study/project/shortcut-study/src', '/usr/bin/python3', '-B',
           '-m', 'shortcut_study.cloud32b_final360.operator', 'replay', '/study/' + manifest_relative.as_posix(),
           f'/cloud-study/study-state/final/shard-{shard:03d}']
    report_path = outputs / 'report.json'
    with report_path.open('x') as out, (outputs / 'stderr.txt').open('x') as err:
        result = subprocess.run(cmd, stdout=out, stderr=err, timeout=1800)
    write_new(outputs / 'exit.json', dict(returncode=result.returncode))
    if result.returncode != 0: raise ValueError('native CPU replay failed; advancement forbidden')
    report = s.collect.read(report_path); operator.validate_replay(report, recorded, stage)
    if (recorded / 'interruption.json').exists(): raise ValueError('interrupted prefix cannot advance')
    stable_export(root, shard)
    if receipt_path.read_bytes() != receipt_bytes: raise ValueError('export receipt changed during replay')
    write_new(outputs / f'advance-final-{shard:03d}-health.json', operator.health_summary(report, shard))
    from health import cumulative
    write_new(outputs / 'cumulative-health.json', cumulative(root, shard))
    if publish and shard != 1 and operator.health_summary(report, shard)['status'] == 'clear':
        publish_advancement(root, shard, checkout / manifest_relative)
    return outputs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'checkout', 'model', 'server', 'vocabulary'):
        cli.add_argument('--' + name, type=Path, required=True)
    cli.add_argument('--manifest-relative', required=True)
    cli.add_argument('--stage', choices=('final',), required=True)
    cli.add_argument('--shard', type=int, required=True); cli.add_argument('--publish-advancement', action='store_true')
    args = cli.parse_args()
    print(replay_export(args.root.resolve(), args.stage, args.shard, args.checkout.resolve(),
                        args.manifest_relative, args.model.resolve(), args.server.resolve(),
                        args.vocabulary.resolve(), args.publish_advancement))


if __name__ == '__main__': main()
