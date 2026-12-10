"""Versioned operational continuation of the unchanged, already running study."""
from pathlib import Path

from ..cloud32b_final360_auto import package as previous
from ..cloud32b_matched import support as s

DIRECTORY = s.STUDY / 'results/planning/cloud32b-final-finish-2026-12-08'
TASK_PACKAGE_SHA = '492d54fbb97f02108ce8b14dac43fbdc2ea334ee075c21b656fa40f896e9737c'
canonical = previous.canonical
inputs = previous.inputs
COUNTS = previous.COUNTS
SHARD_SIZES = previous.SHARD_SIZES


def make():
    task_manifest = previous.DIRECTORY / 'package.json'
    if s.digest(task_manifest) != TASK_PACKAGE_SHA:
        raise ValueError('original scientific package identity changed')
    prior = previous.verify(task_manifest)
    files = dict(prior['files'])
    additions = set(Path(__file__).parent.glob('*.py'))
    additions.update(p for p in (DIRECTORY / 'controller').glob('*') if p.is_file())
    additions.update(DIRECTORY / n for n in ('PROTOCOL.md', 'OPERATIONS.md', 'ANALYSIS.md', 'budget.json'))
    additions.update(s.STUDY / 'tests' / n for n in (
        'test_cloud32b_final360_finish_package.py',
        'test_cloud32b_final360_finish_runtime.py',
        'test_cloud32b_final360_finish_controller.py'))
    additions.add(task_manifest)
    for path in sorted(additions):
        key = path.relative_to(s.ROOT).as_posix()
        digest = s.digest(path)
        if key in files and files[key] != digest:
            raise ValueError('frozen source changed')
        files[key] = digest
    value = dict(prior)
    value.update(
        schema='cloud32b-final360-finish-v1',
        files=files,
        task_package_sha256=TASK_PACKAGE_SHA,
        task_manifest_relative=task_manifest.relative_to(s.ROOT).as_posix(),
        budget_sha256=s.digest(DIRECTORY / 'budget.json'),
        policy_sha256=s.digest(DIRECTORY / 'PROTOCOL.md'),
        behavioral_pause_required=False,
        interim_policy=dict(
            first_batch_independent_review=False,
            clear_batch_continuation='automatic_after_verified_native_replay',
            behavioral_flags='record_and_continue_after_verified_native_replay',
            reporting_thresholds=[12] + list(range(30, 361, 30)),
            summary_notice_labels=False,
            denominator_conversations=360,
            discretionary_termination_requires_user_approval=True,
            integrity_required=True,
            failed_attempt_retries=False))
    return value


def verify(path):
    value = s.collect.read(Path(path))
    if value != make():
        raise ValueError('final360 completion amendment source or policy drift')
    return value


def write(path):
    value = make()
    with Path(path).open('xb') as stream:
        stream.write(canonical(value) + b'\n')
    return value
