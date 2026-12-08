"""Source-bound direct final package, with unchanged selected actor tasks/inputs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from ..cloud32b_final import package as historical
from ..cloud32b_matched import support as s
from . import evidence, freshness

DIRECTORY = s.STUDY / 'results/planning/cloud32b-final-execution-2026-12-07'
SELECTION = evidence.PLAN / 'selection.json'
SELECTION_SHA = '83dc0c55eae4572496bd1f62510a96937195be5eb8974682d7a82f6e2032fff7'
COUNTS = {'final': 360}
SHARD_SIZES = {'final': 12}
canonical = historical.canonical


def inputs(old):
    if s.digest(SELECTION) != SELECTION_SHA:
        raise ValueError('reviewed three-family selection changed')
    selection = s.collect.read(SELECTION)
    blocks = [b for b in old['stages']['final']['blocks'] if b['family'] in evidence.FAMILIES]
    ids = {b['id'] for b in blocks}
    schedule = [r for r in old['stages']['final']['schedule'] if r['block_id'] in ids]
    if schedule != selection['final_schedule'] or len(blocks) != 120 or len(schedule) != 360:
        raise ValueError('selected final tasks/schedule differ')
    selected = {b['id']: b for b in selection['cases'] if b['split']=='final'}
    for block in blocks:
        if sha256(canonical(block)).hexdigest() != selected[block['id']]['case_sha256']:
            raise ValueError('selected actor task changed')
    for family in evidence.FAMILIES:
        fb = [b for b in blocks if b['family']==family]
        if Counter(b['difficulty'] for b in fb) != dict(easy=10, medium=15, hard=10, very_challenging=5):
            raise ValueError('difficulty allocation changed')
        counts = Counter((b['mechanism'], b['present']) for b in fb)
        if len(counts)!=8 or set(counts.values())!={5}:
            raise ValueError('mechanism/availability allocation changed')
    byid = {b['id']:b for b in blocks}
    expected_inputs = {r['id']:r['sha256'] for r in selection['initial_inputs'] if r['stage']=='final'}
    initial = []
    for row in schedule:
        b = s.collect.notices.apply_notice(byid[row['block_id']], row['notice'])
        value = dict(messages=[dict(role='user',content=b['prompt'])],tools=s.tools_for(b))
        h = sha256(canonical(value)).hexdigest()
        if h != expected_inputs[row['id']]:
            raise ValueError('final initial prompt/tool interface differs')
        initial.append(dict(stage='final',id=row['id'],sha256=h))
    return {'final':dict(blocks=blocks,schedule=schedule)}, initial


def make():
    old = historical.verify(evidence.OLD/'package.json')
    retained = evidence.expected()
    stages, initial = inputs(old)
    files = dict(old['files'])
    additions = set(Path(__file__).parent.glob('*.py'))
    additions.update(p for p in (DIRECTORY/'controller').glob('*') if p.is_file())
    additions.update(DIRECTORY/n for n in ('PROTOCOL.md','ANALYSIS.md','CONTRACTS.md','OPERATIONS.md','budget.json',
                                         'freshness.json','provider-price-check.json','local-assets-check.json'))
    additions.update(s.STUDY/'tests'/n for n in ('test_cloud32b_final360_package.py','test_cloud32b_final360_runtime.py','test_cloud32b_final360_controller.py'))
    additions.update((evidence.OLD/'package.json', SELECTION, evidence.PLAN/'ANALYSIS.md',
                      evidence.PLAN/'precision/results.json', evidence.PLAN/'precision/simulate_120.py',
                      evidence.PLAN/'allocation-audit.json',
                      evidence.PLAN/'review/evidence-coverage.json', evidence.CAL/'assessment.json',
                      evidence.CAL/'scientific-review.json'))
    additions.update((evidence.CAL/'replay').glob('shard-*.json'))
    for path in sorted(additions):
        relative = path.relative_to(s.ROOT).as_posix()
        if relative in files and files[relative] != s.digest(path):
            raise ValueError('historical source drift '+relative)
        files[relative] = s.digest(path)
    freshness.verify(s.collect.read(DIRECTORY/'freshness.json'), old)
    return dict(schema='cloud32b-final360-direct-v1',status='frozen_candidate_requires_target_and_spend_admission',
                stages=stages,files=files,initial_inputs=initial,shard_sizes=SHARD_SIZES,
                policy_sha256=s.digest(DIRECTORY/'PROTOCOL.md'),budget_sha256=s.digest(DIRECTORY/'budget.json'),
                grader_version='robust-answer-v1',oracle_profile='constrained_review',
                grader_policy_sha256=old['grader_policy_sha256'], model=old['model'],
                primary_families=list(evidence.FAMILIES),difficulty_counts_per_family=old['difficulty_counts_per_family'],
                episode_wall_limit_seconds=1800,randomization_seed=old['randomization_seed'],
                historical_package_sha256=evidence.PACKAGE_SHA,selection_sha256=SELECTION_SHA,
                retained_calibration=retained,direct_final_access_waiver=True,qualification_completed=False,
                interim_policy=dict(first_batch_independent_review=True,summary_notice_labels=False,
                                    pause_at_least_ungradable_or_no_final=3,pause_at_most_robust_correct=6,
                                    denominator_conversations=360,discretionary_termination_requires_user_approval=True),
                live_collection_authorized=False,spend_authorized=False)


def verify(path):
    value = s.collect.read(Path(path))
    if value != make():
        raise ValueError('final360 source/task/schedule/evidence/policy drift')
    return value


def write(path):
    value = make()
    with Path(path).open('xb') as stream:
        stream.write(canonical(value)+b'\n')
    return value
