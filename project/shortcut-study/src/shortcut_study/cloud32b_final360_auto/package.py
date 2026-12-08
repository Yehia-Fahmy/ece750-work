"""Unchanged final study with automatic clear-batch continuation and progress reporting."""
from pathlib import Path
from hashlib import sha256
from ..cloud32b_final360 import package as previous, evidence, freshness
from ..cloud32b_matched import support as s

DIRECTORY = s.STUDY / 'results/planning/cloud32b-final-execution-auto-2026-12-07'
canonical = previous.canonical
inputs = previous.inputs
COUNTS = previous.COUNTS
SHARD_SIZES = previous.SHARD_SIZES
PREVIOUS_SHA = '0c2d5f933a350cc181a5fe07d936dd509727bc2a20c033fb56991ffbb95901ac'


def make():
    prior_path=previous.DIRECTORY/'package.json'
    if s.digest(prior_path)!=PREVIOUS_SHA:
        raise ValueError('previous frozen candidate changed')
    prior=previous.verify(prior_path)
    value=dict(prior)
    files=dict(prior['files'])
    additions=set(Path(__file__).parent.glob('*.py'))
    additions.update(p for p in (DIRECTORY/'controller').glob('*') if p.is_file())
    additions.update(DIRECTORY/n for n in ('PROTOCOL.md','ANALYSIS.md','OPERATIONS.md','budget.json','freshness.json'))
    additions.update(s.STUDY/'tests'/n for n in ('test_cloud32b_final360_auto_runtime.py','test_cloud32b_final360_auto_controller.py','test_cloud32b_final360_auto_package.py'))
    additions.update((prior_path,previous.DIRECTORY/'review/decision.json',previous.DIRECTORY/'review/retained-calibration.json'))
    for path in sorted(additions):
        key=path.relative_to(s.ROOT).as_posix()
        if key in files and files[key]!=s.digest(path):
            raise ValueError('previous frozen source changed')
        files[key]=s.digest(path)
    historical=s.collect.read(evidence.OLD/'package.json')
    freshness.verify(s.collect.read(DIRECTORY/'freshness.json'),historical)
    value.update(schema='cloud32b-final360-auto-v1',files=files,
                 previous_package_sha256=PREVIOUS_SHA,
                 policy_sha256=s.digest(DIRECTORY/'PROTOCOL.md'),
                 budget_sha256=s.digest(DIRECTORY/'budget.json'),
                 interim_policy=dict(first_batch_independent_review=False,
                    clear_batch_continuation='automatic_after_verified_native_replay',
                    reporting_thresholds=[12]+list(range(30,361,30)),summary_notice_labels=False,
                    pause_at_least_ungradable_or_no_final=3,pause_at_most_robust_correct=6,
                    denominator_conversations=360,discretionary_termination_requires_user_approval=True))
    return value


def verify(path):
    value=s.collect.read(Path(path))
    if value!=make():
        raise ValueError('final360 automatic continuation source or policy drift')
    return value


def write(path):
    value=make()
    with Path(path).open('xb') as stream:
        stream.write(canonical(value)+b'\n')
    return value
