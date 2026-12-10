"""Append-only scheduling controls; never call provider termination or stop rental units."""
import json
from pathlib import Path
import time

from rental import write_new
from replay_export import publish_files
from shortcut_study.cloud32b_final360_finish import operator
from shortcut_study.cloud32b_matched import support as s


def pause(root, manifest, assets_sha256, prefix_seals, reason):
    directory = root / 'controls'; directory.mkdir(exist_ok=True, mode=0o700)
    paths = sorted(directory.glob('pause-*.json'))
    if paths and not (directory / paths[-1].name.replace('pause-', 'resume-')).exists() and not (directory / ('finish-' + paths[-1].stem + '-waiver.json')).exists():
        previous = s.collect.read(paths[-1])
        if previous['reason'] != 'batch_health_requires_technical_review' or reason == previous['reason']:
            return paths[-1]  # Keep an unresolved integrity hold; preserve old behavior pause if a new integrity fault follows.
    generation = len(paths) + 1
    value = dict(schema='cloud32b-final360-pause-v1', package_sha256=s.digest(manifest),
                 assets_sha256=assets_sha256, generation=generation, completed_shard=len(prefix_seals),
                 prefix_seals=prefix_seals, reason=reason, created_unix=time.time())
    path = directory / f'pause-{generation:04d}.json'; write_new(path, value)
    return path


def verify_local(root, manifest, amendment, *, allow_behavior_boundary=False):
    directory = root / 'controls'
    paths = sorted(directory.glob('pause-*.json'))
    if [p.name for p in paths] != [f'pause-{i:04d}.json' for i in range(1, len(paths) + 1)]:
        raise ValueError('pause generations differ')
    resumes = {p.name for p in directory.glob('resume-*.json')}
    if not resumes.issubset({p.name.replace('pause-', 'resume-') for p in paths}):
        raise ValueError('orphan resume')
    for generation, path in enumerate(paths, 1):
        value = s.collect.read(path)
        if (value.get('schema') != 'cloud32b-final360-pause-v1' or
                value.get('package_sha256') != s.digest(manifest) or value.get('generation') != generation or
                type(value.get('completed_shard')) is not int or
                value['completed_shard'] != len(value.get('prefix_seals', {}))):
            raise ValueError('pause is not bound to this package and prefix')
        resume_path = directory / f'resume-{generation:04d}.json'
        if not resume_path.exists():
            waiver_path = directory / f'finish-pause-{generation:04d}-waiver.json'
            if value.get('reason') != 'batch_health_requires_technical_review': return False
            if not waiver_path.exists():
                if allow_behavior_boundary: continue
                return False
            waiver = s.collect.read(waiver_path)
            expected = {key: value[key] for key in ('package_sha256', 'assets_sha256', 'generation', 'completed_shard', 'prefix_seals')}
            expected.update(schema='cloud32b-final360-finish-pause-waiver-v1', pause_sha256=s.digest(path),
                            execution_amendment_sha256=s.digest(amendment), behavioral_pause_waived=True, integrity_required=True)
            if any(type(waiver.get(k)) is not type(v) or waiver[k] != v for k,v in expected.items()):
                raise ValueError('behavioral pause waiver differs')
            # Full health/replay/waiver bindings are rechecked by the remote operator before each collection.
            continue
        resume = s.collect.read(resume_path)
        expected = {key: value[key] for key in ('package_sha256', 'assets_sha256', 'generation',
                                                'completed_shard', 'prefix_seals')}
        expected.update(schema='cloud32b-final360-resume-v1', pause_sha256=s.digest(path),
                        reviewed=True)
        if (any(type(resume.get(k)) is not type(v) or resume[k] != v for k, v in expected.items()) or
                any(not isinstance(resume.get(k), str) or not resume[k].strip()
                    for k in ('reviewer', 'rationale'))):
            raise ValueError('resume does not bind exact pause and independent technical review')
    return True


def publish(root):
    directory = root / 'controls'
    files = {p.name: p.read_text() for p in sorted(directory.glob('*.json'))}
    if files: publish_files(root, files)
