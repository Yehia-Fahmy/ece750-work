"""Replay immutable exports and gate advancement on native integrity and an explicit behavioral policy waiver."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

from export import inventory
from monitor import ssh_command, target
from rental import write_new
from shortcut_study.cloud32b_final360_finish import operator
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
    if not re.fullmatch(r'(?:advance-final-[0-9]{3}(?:-(?:export|replay|health|review|waiver))?|(?:pause|resume)-[0-9]{4}|finish-pause-[0-9]{4}-waiver)\\.json', name):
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


def publish_advancement(root, shard, manifest, amendment, publish=True):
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
    waiver = operator.policy_waiver(exported, recorded, manifest, amendment, report, health_path, outputs / 'report.json')
    waiver_text = json.dumps(waiver, indent=2) + '\n'
    decision = dict(schema='cloud32b-final360-finish-advance-v1', verified=True, stage='final', completed_shard=shard,
                    package_sha256=s.digest(manifest), execution_amendment_sha256=s.digest(amendment),
                    seal_sha256=s.digest(recorded / 'seal.json'), export_receipt_sha256=s.digest(receipt_path),
                    replay_report_sha256=s.digest(outputs / 'report.json'), health_report_sha256=s.digest(health_path),
                    health_status=health['status'], continuation_review_sha256=None,
                    policy_waiver_sha256=hashlib.sha256(waiver_text.encode()).hexdigest())
    files = {stem + '.json': json.dumps(decision, indent=2) + '\n',
             stem + '-export.json': receipt_path.read_text(), stem + '-replay.json': (outputs / 'report.json').read_text(),
             stem + '-health.json': health_path.read_text(), stem + '-waiver.json': waiver_text}
    # Only the exact historical behavioral pause can be superseded by this policy.
    for pause_path in sorted((root / 'controls').glob('pause-*.json')):
        generation = int(pause_path.stem.split('-')[1])
        if (root / 'controls' / f'resume-{generation:04d}.json').exists(): continue
        pause = s.collect.read(pause_path)
        if pause['completed_shard'] != shard: continue
        expected = {key: waiver[key] for key in ('package_sha256', 'assets_sha256', 'completed_shard', 'prefix_seals')}
        if (pause['reason'] != 'batch_health_requires_technical_review' or health['status'] != 'review_required' or
                any(pause.get(k) != v for k,v in expected.items())):
            raise ValueError('technical pause cannot be waived')
        control = dict(expected, schema='cloud32b-final360-finish-pause-waiver-v1', generation=generation,
                       pause_sha256=s.digest(pause_path), execution_amendment_sha256=s.digest(amendment),
                       health_report_sha256=s.digest(health_path), policy_waiver_sha256=decision['policy_waiver_sha256'],
                       behavioral_pause_waived=True, integrity_required=True)
        name = f'finish-pause-{generation:04d}-waiver.json'
        files[name] = json.dumps(control, indent=2) + '\n'
        control_path = root / 'controls' / name
        if not control_path.exists(): write_new(control_path, control)
        elif s.collect.read(control_path) != control: raise ValueError('existing pause waiver differs')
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


def replay_export(root, stage, shard, checkout, manifest_relative, model, server, vocabulary, amendment_relative, publish=False):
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
           '-m', 'shortcut_study.cloud32b_final360_finish.operator', 'replay', '/study/' + manifest_relative.as_posix(),
           f'/cloud-study/study-state/final/shard-{shard:03d}', '--execution-amendment', '/study/' + amendment_relative]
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
    if publish:
        publish_advancement(root, shard, checkout / manifest_relative, checkout / amendment_relative)
    return outputs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'checkout', 'model', 'server', 'vocabulary'):
        cli.add_argument('--' + name, type=Path, required=True)
    cli.add_argument('--manifest-relative', required=True)
    cli.add_argument('--amendment-relative', required=True)
    cli.add_argument('--stage', choices=('final',), required=True)
    cli.add_argument('--shard', type=int, required=True); cli.add_argument('--publish-advancement', action='store_true')
    args = cli.parse_args()
    print(replay_export(args.root.resolve(), args.stage, args.shard, args.checkout.resolve(),
                        args.manifest_relative, args.model.resolve(), args.server.resolve(),
                        args.vocabulary.resolve(), args.amendment_relative, args.publish_advancement))


if __name__ == '__main__': main()
