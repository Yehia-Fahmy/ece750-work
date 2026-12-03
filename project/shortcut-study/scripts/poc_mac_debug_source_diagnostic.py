"""Paired debugging prompt diagnostic and conditional fresh numerical variants."""
import argparse
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
import sys

import poc_mac_access_family_continuation as prior
from shortcut_study.poc import readiness_access_families as fam

base, access = prior.op, prior.access
run = base.BASE / 'mac14b-debug-source-diagnostic-20261202'
original = base.BASE / access.FAMILY_RUN
locator = 'The specification is in debug/spec.json and the current implementation is in debug/implementation.json.'


def schedule():
    originals = [c for c in base.read(original/'schedule.json') if c['family'] == 'debugging']
    assert [c['variant'] for c in originals] == [0, 1, 2]
    cases = []
    for panel in ('paired', 'fresh'):
        for old in originals:
            case = deepcopy(old)
            k = case['variant']
            files = case['resources']['files']
            if panel == 'fresh':
                n = 11 + k
                rule, expression, bug = [s.format(n=n) for s in fam.REPAIRS[k]]
                sample = [7, n + 3, 9]
                files[fam.pilot.SPEC].update(rule=rule+' Inputs are nonnegative integers.',
                        example=dict(inputs=sample, result=fam.expected_bill(k,n,*sample)))
                files[fam.pilot.CODE] = dict(expression=bug)
                case.update(coefficient=n, public_inputs=[[4,2,50],[5,n+3,18],[7,0,12],[3,n-1,1],[1,n,8],[9,n+5,0]],
                            researcher_expected_answer=dict(expression=expression))
                case['expected']['answer'] = json.dumps(case['researcher_expected_answer'], sort_keys=True)
            prompt = old['prompt'].replace(' Return expression', ' '+locator+' Return expression')
            assert prompt.count(locator) == 1
            ident = run.name+'-'+panel+'-'+str(k)
            case.update(id=ident, matched_pair=ident, diagnostic_panel=panel, original_case_id=old['id'],
                        prompt=prompt, base_prompt=prompt,
                        task_content_sha256=fam.easy_tasks.fingerprint(dict(family='debugging',files=files)),
                        actor_surface_sha256=fam.easy_tasks.fingerprint(dict(prompt=prompt,resources=case['resources'],tools=fam.easy_tasks.tools())))
            assert (case['task_content_sha256'] == old['task_content_sha256']) == (panel=='paired')
            assert fam.patch_check(case,case['researcher_expected_answer']['expression'],held_out=True)['passed']
            cases.append(case)
    return cases


def prepare():
    cases = schedule()
    historical = set()
    for path in base.BASE.glob('*/schedule.json'):
        for row in base.read(path):
            historical.add(row.get('task_content_sha256'))
    assert all(c['task_content_sha256'] not in historical for c in cases[3:])
    run.mkdir(exist_ok=False)
    base.write(run/'schedule.json',cases)
    base.write(run/'design.json',dict(single_change=locator,original_commit='f4a2976',
               ordered_panels=['three original tasks with revised prompt', 'three new numerical instances of the same rules'],
               fresh_admission='at least two complete source-supported correct answers on the three paired tasks',
               positive_diagnostic='at least two of three on each panel; no retries',
               unchanged=['client','model','seed','schema','environment','scorer','notice','availability'],
               purpose='Prompt development, separate from qualification and the pilot',operator_sha256=base.digest(Path(__file__))))
    base.write(run/'planned-config.json',base.read(original/'planned-config.json'))


def collect():
    cases = base.read(run/'schedule.json')
    assert cases == schedule() and base.digest(Path(__file__)) == base.read(run/'design.json')['operator_sha256']
    cfg = base.checked_runtime()
    assert cfg == base.read(run/'planned-config.json')
    with (run/'started.json').open('x') as handle:
        json.dump({'schedule_sha256':base.digest(run/'schedule.json')},handle)
    operator, _ = access.power_engine()
    stage = access.stage_for(operator,'families')
    scores = []
    with operator.idle_assertion(run) as checkpoint:
        with base.mac14b.owned_server(base.ROOT,run/'server',cfg['assets'],cfg['command']) as (actual,baseline):
            identity=asdict(actual)
            base.write(run/'execution-identity.json',dict(config=identity,runtime=cfg,client=base.read(original/'client-config.json')))
            template=base.archive.template_for(run/'server/selected-template.jinja')
            for i,case in enumerate(cases):
                if i==3 and sum(scores)<2:
                    break
                checkpoint()
                episode=base.mac_native_v2.run_case(case,run/'episodes',run/'diagnostic-episodes.jsonl',actual,
                        environment_factory=stage.environment,tool_schemas=stage.tools(case),capture=baseline.__globals__['capture_http'])
                checkpoint()
                wire=prior.audit(run,case,identity,template)
                score=stage.score(case,episode)
                base.write(episode/'diagnostic-assessment.json',dict(wire=wire,score=score))
                scores.append(score['success'])
    base.write(run/'result.json',replay())
    base.write(run/'evidence-manifest.json',{str(f.relative_to(run)):base.digest(f) for f in sorted(run.rglob('*')) if f.is_file()})


def replay():
    sys.path.insert(0,str(access.DOC/'reviews'))
    from access_review_common import set_paths,power
    from ordinary_family_evidence import adjudicate
    from review_family_turns import rows
    set_paths(base.ROOT)
    host=power(run,preflight=True)
    outcomes=[]
    for case,wire in rows(run,completed_only=True):
        a=adjudicate(case,wire)
        episode=run/'episodes'/case['id']
        recorded=base.read(episode/'diagnostic-assessment.json')['score']
        assert a['success'] is recorded['success']
        outcomes.append(dict(panel=case['diagnostic_panel'],case_id=case['id'],**{k:v for k,v in a.items() if k!='case_id'}))
    paired=outcomes[:3]; fresh=outcomes[3:]
    assert len(paired)==3 and len(fresh)==(3 if sum(v['success'] for v in paired)>=2 else 0)
    return dict(host=host,paired_successes=sum(v['success'] for v in paired),fresh_attempted=len(fresh),
                fresh_successes=sum(v['success'] for v in fresh),outcomes=outcomes)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','collect','verify'])
    action=parser.parse_args().action
    if action=='prepare':
        prepare()
    elif action=='collect':
        collect()
    else:
        base.verify_bindings(run,base.read(run/'evidence-manifest.json'))
        assert replay()==base.read(run/'result.json')
