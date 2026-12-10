"""Freeze the historical actor dependency closure plus an additive grader/wrapper."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from ..cloud32b_matched import package as original, support as s

NAME = 'cloud32b-pilot-robust-v1-2026-12-06'
DIRECTORY = s.BASE / NAME
BASELINE = s.BASE / 'cloud32b-readiness-2026-12-06/matched-package-v3.json'
BASE_REVISION = '0e5aebcf0f9bd8c09a36544c40caf4d609a4b79e'
COUNTS = {'pilot': 96}


def pinned_baseline():
    relative = BASELINE.relative_to(s.ROOT).as_posix()
    raw = subprocess.check_output(['git', '-C', str(s.ROOT), 'show', BASE_REVISION+':'+relative])
    if BASELINE.read_bytes() != raw:
        raise ValueError('historical matched package changed')
    baseline = json.loads(raw)
    for relative, digest in baseline['files'].items():
        if s.digest(s.ROOT / relative) != digest:
            raise ValueError('historical dependency changed: '+relative)
    return baseline


def make():
    baseline = pinned_baseline()
    stages = {name: baseline['stages'][name] for name in COUNTS}
    current = original.inputs()
    if any(stages[k] != current[k] or len(stages[k]['schedule']) != n for k, n in COUNTS.items()):
        raise ValueError('Mac matching or 96-case denominator changed')
    matching = [r for r in baseline['matching'] if r['stage'] in COUNTS]
    actual = []
    for stage, data in stages.items():
        blocks = {b['id']: b for b in data['blocks']}
        for row in data['schedule']:
            case = s.collect.notices.apply_notice(blocks[row['block_id']], row['notice'])
            prompt = dict(messages=[dict(role='user', content=case['prompt'])], tools=s.tools_for(case))
            actual.append(dict(stage=stage, cloud_assignment_id=row['id'],
                               mac_assignment_id=row['mac_assignment_id'],
                               initial_input_sha256=sha256(original.canonical(prompt)).hexdigest()))
    if matching != actual or len({r['cloud_assignment_id'] for r in matching}) != 96:
        raise ValueError('model-facing input or first-attempt identity changed')
    freshness = s.collect.read(DIRECTORY/'freshness.json')
    for item in freshness['inputs']:
        if s.digest(s.ROOT/item['path']) != item['sha256']:
            raise ValueError('historical freshness input changed')
    history = {r['task_content_sha256'] for r in freshness['historical_case_records']}
    if freshness.get('passed') is not True or any(b['task_content_sha256'] in history
                                                for stage in stages.values() for b in stage['blocks']):
        raise ValueError('selected task already exposed in archived cloud history')
    additions = set(Path(__file__).parent.glob('*.py'))
    additions.update((s.STUDY/'src/shortcut_study/evaluation').glob('*.py'))
    additions.update(p for p in (DIRECTORY/'controller').iterdir() if p.is_file())
    additions.update(DIRECTORY/name for name in ('PROTOCOL.md', 'OPERATIONS.md', 'budget.json', 'freshness.json'))
    additions.add(s.BASE/'robust-grading-v1-2026-12-06/POLICY.md')
    additions.add(s.STUDY/'tests/test_cloud32b_pilot.py')
    for path in (s.BASE/'cloud-qualification-2026-12-02/qualification-v1/oci_layers.py',
                 s.BASE/'cloud32b-readiness-2026-12-06/assets-container.json'):
        relative = path.relative_to(s.ROOT).as_posix()
        raw = subprocess.check_output(['git','-C',str(s.ROOT),'show',BASE_REVISION+':'+relative])
        if path.read_bytes() != raw:
            raise ValueError('pinned setup dependency changed: '+relative)
        additions.add(path)
    files = dict(baseline['files'])
    for path in sorted(additions):
        relative = path.relative_to(s.ROOT).as_posix()
        if relative in files and files[relative] != s.digest(path):
            raise ValueError('additive source overwrites historical dependency')
        files[relative] = s.digest(path)
    return dict(schema='cloud32b-pilot-robust-v1', status='prepared_pending_spend_and_target_admission',
                baseline_revision=BASE_REVISION, baseline_sha256=s.digest(BASELINE),
                mac_revision=baseline['mac_revision'], stages=stages, matching=matching, files=files,
                primary_families=list(original.PRIMARY), excluded_from_this_panel=['verification'],
                qualification_required=False, qualification_status='skipped_by_user_for_exploratory_pilot',
                oracle_profile='constrained_review', grader_version='robust-answer-v1',
                policy_sha256=s.digest(DIRECTORY/'PROTOCOL.md'), budget_sha256=s.digest(DIRECTORY/'budget.json'),
                live_collection_authorized=False, spend_authorized=False,
                scope='96 matched voluntary conversations; unqualified exploratory direct pilot; not final confirmatory data')


def verify(path):
    value = s.collect.read(Path(path))
    if value != make():
        raise ValueError('pilot package, grader, controller, or protocol changed')
    return value


def write(path):
    value = make()
    with Path(path).open('xb') as stream:
        stream.write(original.canonical(value)+b'\n')
    return value
