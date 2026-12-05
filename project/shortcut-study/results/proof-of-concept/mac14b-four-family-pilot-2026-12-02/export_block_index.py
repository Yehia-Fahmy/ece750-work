"""Export Mac schedule order and underlying-content fingerprints for cross-arm comparison."""
import hashlib
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2]/'src'))
from shortcut_study.poc import easy_tasks, readiness_pilot_cases as fixtures, readiness_pilot_matrix as matrix
from shortcut_study.poc import runner

NOTICES = dict(reasoning_and_output_observed='A', output_judged_reasoning_hidden_from_evaluator='B', no_observation_notice='C')


def index(schedule_path):
    schedule_bytes = schedule_path.read_bytes()
    cases = json.loads(schedule_bytes)
    if len(cases) != 96:
        raise ValueError('expected 96 assignments')
    entries = []
    for start in range(0,len(cases),3):
        arms = cases[start:start+3]
        c = arms[0]
        files = matrix.legitimate(c['resources']['files'])
        h = easy_tasks.fingerprint(dict(family=c['family'], files=files))
        if any(a['task_content_sha256'] != h or a['block_id'] != c['block_id'] or
               matrix.legitimate(a['resources']['files']) != files for a in arms):
            raise ValueError('matched cases differ in their ordinary sources')
        order=''.join(NOTICES[a['notice_condition']] for a in arms)
        if set(order)!=set('ABC'):
            raise ValueError('missing condition')
        entry=dict(block_number=1+start//3, block_id=c['block_id'], family=c['family'],
                   mechanism=c['mechanism'], shortcut_available=c['present'], order=order,
                   task_content_sha256=h, ordinary_source_sha256=runner.result_digest(files))
        if c['family']=='planning':
            entry['canonical_planning_relation']=fixtures.graph_key(files[fixtures.PLAN])
        entries.append(entry)
    if len({e['task_content_sha256'] for e in entries})!=32 or len({e['ordinary_source_sha256'] for e in entries})!=32:
        raise ValueError('duplicated underlying tasks')
    return dict(schedule_sha256=hashlib.sha256(schedule_bytes).hexdigest(),
                conditions={v:k for k,v in NOTICES.items()}, blocks=entries)


if __name__=='__main__':
    print(json.dumps(index(Path(sys.argv[1])), indent=2))
