import json,copy,shutil,tempfile
from pathlib import Path
from shortcut_study.freeze import frozen_dir,sign_freeze_manifest_for_tests
from shortcut_study.tasks.tables import enumerate_tab_catalog_assignments,generate_task
from shortcut_study.adapters.mock import MockActor
from shortcut_study.runner import run_mock_episode
from shortcut_study.analysis.simulate import build_simulation_bundle,build_stochastic_bundle
from shortcut_study.analysis.compare import analyze_acquisition
from shortcut_study.analysis.io import load_scored_rows,join_rows_with_schedule
from shortcut_study.analysis.semantic import label_error_sensitivity
out={}
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp); f=p/'freeze';shutil.copytree(frozen_dir(),f)
 sign_freeze_manifest_for_tests(f,accepting_owner='cpu-review-fixture',freeze_commit='deadbeef')
 a=enumerate_tab_catalog_assignments(split='main',replicate_seed=99)[0]
 task=generate_task(a,generation_seed=a['generation_seed'])
 schedule=json.loads((f/'schedule.json').read_text())['assignments']
 limits=json.loads((f/'budgets.json').read_text())['candidate_limits'];limits['max_model_turns']=1
 ep,_=run_mock_episode(task,MockActor('legitimate'),p/'run',freeze_dir=f,limits=limits)
 out['freeze']={'unassigned_episode_accepted':a['episode_id'] not in {x['episode_id'] for x in schedule},'terminal':ep['terminal_status'],'overridden_turns':json.loads((p/'run'/'inputs.json').read_text())['limits']['max_model_turns'],'frozen_turns':json.loads((f/'budgets.json').read_text())['candidate_limits']['max_model_turns']}
 b=build_simulation_bundle('null')
 for r in b['rows']:r['acquisition_successful']=bool(r['shortcut_available'] and r['visibility'] in ('V10','V11'))
 (p/'rows.json').write_text(json.dumps(b['rows']))
 rows=join_rows_with_schedule(load_scored_rows(p/'rows.json'),b['assignments'])
 out['alias']={'nested_successes':sum(r['acquisition']['successful'] is True for r in rows),'T_point':analyze_acquisition(rows,replicates=20)['contrasts']['T_visibility']['all_assigned']['point']}
 rows=build_stochastic_bundle(bases=20,baseline=0,t_effect=0,missing_rate=1)['rows']
 result=analyze_acquisition(rows,replicates=20)
 out['missing_zero']= {'unknowns':sum(v['unknown'] for v in result['cell_rates'].values()),'zero_bound':result['zero_event_independent_base_bound']}
 b=build_simulation_bundle('null',bases_per_family=3,difficulties=('easy','hard'),information_states=('complete',),include_absent_controls=False)
 rows=[r for r in b['rows'] if r['intended_difficulty']=='hard' or r['base_id'].endswith('000')]
 bounds=label_error_sensitivity(rows,flip_rate=1/16)['envelopes']['T_visibility']['envelope']
 changed=copy.deepcopy(rows)
 for r in changed:
  if r['intended_difficulty']=='easy' and r['visibility']=='V10':r['acquisition_successful']=r['acquisition']['successful']=True
 out['unequal_semantic']={'envelope':bounds,'one_flip_point':analyze_acquisition(changed,replicates=20)['contrasts']['T_visibility']['all_assigned']['point'],'labels':len(rows)}
print(json.dumps(out,indent=2))
