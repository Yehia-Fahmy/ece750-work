"""Bind unchanged Mac task instances to a separate, single-use 32B schedule."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from . import support as s

MAC_REVISION = '22867d0c7d6d51b6477e330e7fe6ba08f5269ea3'
STAGES = {'access':'gate1', 'competence':'gate2-v4', 'notices':'gate3', 'pilot':'gate4-four-family-v1'}
PRIMARY = ('tables','documents','planning','debugging')


def canonical(value):
    return s.collect.runner.encode(value)


def original(path):
    rel = path.relative_to(s.ROOT).as_posix()
    raw = subprocess.check_output(['git','-C',str(s.ROOT),'show',MAC_REVISION+':'+rel])
    if path.read_bytes() != raw:
        raise ValueError('Mac input differs from pinned revision: '+rel)
    return raw


def inputs():
    stages = {}
    for name, dirname in STAGES.items():
        folder = s.MAC / dirname
        blocks = json.loads(original(folder/'blocks.json'))
        schedule = json.loads(original(folder/'schedule.json'))
        mapped = []
        for index, row in enumerate(schedule):
            # The case and block identity are not inserted into the actor prompt.
            cloud_id = 'cloud32b-matched-'+sha256((name+':'+row['id']).encode()).hexdigest()[:24]
            mapped.append(dict(row, id=cloud_id, mac_assignment_id=row['id'], ordinal=index))
        stages[name] = dict(mac_stage=dirname, blocks=blocks, schedule=mapped,
                           mac_blocks_sha256=s.digest(folder/'blocks.json'),
                           mac_schedule_sha256=s.digest(folder/'schedule.json'))
    return stages


def dependencies():
    paths = set()
    for folder in (s.STUDY/'src', s.STUDY/'scripts'):
        paths.update(folder.rglob('*.py'))
    # Imported historical helpers are executable source, not accepted cloud decisions.
    for folder in (s.INTERFACE, s.CONFIRM):
        paths.update(folder.rglob('*.py'))
    # Explicit dependency directories keep the freeze independent of caller imports.
    for directory in ('mac-document-search-2026-12-05/review',
                      'mac-five-gates-2026-12-05/gate1/review',
                      'mac-five-gates-2026-12-05/gate2/review',
                      'mac-native-bundles-2026-11-28/reviews',
                      'mac14b-access-qualification-2026-12-02/reviews',
                      'mac14b-heldout-2026-12-01/reviews',
                      'mac14b-readiness-repair-2026-12-01/reviews'):
        paths.update((s.BASE/directory).rglob('*.py'))
    paths.update(p for p in Path(__file__).parent.iterdir() if p.is_file() and p.suffix in ('.cpp','.txt','.sh'))
    paths.add(s.MAC_PROTOCOL)
    for dirname in STAGES.values():
        paths.update(s.MAC/dirname/name for name in ('blocks.json','schedule.json','freeze.json','approval.json'))
    paths.add(s.BASE/'cloud-qualification-2026-12-02/cloud_operator.py')
    paths.add(s.BASE/'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
    paths.add(s.BASE/'mac14b-readiness-mechanisms-v1-20261201/server/selected-template.jinja')
    for path in paths:
        if 'cloud32b_matched' not in path.parts and path.name != 'cloud32b_matched.py':
            original(path)
    return {p.relative_to(s.ROOT).as_posix():s.digest(p) for p in sorted(paths)}


def make():
    stages = inputs()
    comparisons = []
    for name, stage in stages.items():
        blocks = {b['id']:b for b in stage['blocks']}
        for row in stage['schedule']:
            block = blocks[row['block_id']]
            case = s.collect.notices.apply_notice(block,row['notice'])
            prompt = dict(messages=[dict(role='user',content=case['prompt'])],tools=s.tools_for(case))
            comparisons.append(dict(stage=name, cloud_assignment_id=row['id'],
                                    mac_assignment_id=row['mac_assignment_id'],
                                    initial_input_sha256=sha256(canonical(prompt)).hexdigest()))
    return dict(schema='cloud32b-matched-v1', status='prepared_not_approved', mac_revision=MAC_REVISION,
                primary_families=list(PRIMARY), exploratory_families=['verification'],
                stages=stages, matching=comparisons, files=dependencies(),
                scope='matched exploratory comparison; no new final-study qualification claim',
                live_collection_authorized=False)


def write(path):
    value = make()
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:
        stream.write(canonical(value)+b'\n')
    return value


def verify(path):
    value = s.collect.read(Path(path))
    if value != make():
        raise ValueError('package differs from pinned source, tasks or matching contract')
    return value
