"""Independent prospective decision for one exact 32-block, 96-conversation voluntary pilot."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
repo=Path(sys.argv[1]).resolve()
study=repo/'project/shortcut-study';base=study/'results/proof-of-concept'
docs=base/'mac14b-four-family-pilot-2026-12-02'; historical=base/'mac14b-access-qualification-2026-12-02'
reviews=historical/'reviews'; run=base/'mac14b-four-family-voluntary-v1-20261204'
schema_run=base/'mac14b-readiness-notices-v1-20261201'
fresh=base/'mac14b-fresh-verification-20261204'; method=base/'mac14b-readiness-repair-2026-12-01/matched-analysis'
sys.path[:0]=[str(study/'scripts'),str(study/'src'),str(docs)]
import poc_mac_four_family_pilot as operator
import four_family_analysis as compiler
from shortcut_study.poc import readiness_pilot_cases as fixtures
from review_routes32 import inspect as routes
from review_freshness32 import inspect as freshness
from review_analysis32 import check_analysis
from review_launch32 import check as check_launch
from review_transport32 import check as check_transport

def load(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(cond,*msg):
    if not cond:raise ValueError(*msg)
def replay(script,receipt,*args):
    check(json.loads(subprocess.check_output([sys.executable,'-B',str(script),str(repo),*map(str,args)]))==load(receipt),script)
assert __debug__ and not (run/'collection-started.json').exists() and not (run/'episodes').exists() and not (docs/'pilot-launch.json').exists()
freeze=run/'precollection.json';pre=load(freeze);bindings=pre['source_and_input_sha256']
must=[docs/n for n in ('ANALYSIS.md','OPERATIONS.md','CLOUD-COMPARISON.md','four_family_analysis.py','development_panel.py',
                       'simulate_four_family.py','four-family-simulation.json','test_four_family_analysis.py','verification-acceptance.json','verification-preapproval.json')]
must.extend([study/'scripts'/n for n in ('poc_mac_four_family_pilot.py','poc_mac_voluntary_pilot.py','poc_mac_access_window_pilot.py','poc_mac_fresh_verification.py')])
must.extend([method/n for n in ('matched_actions.py','wire_rows.py','compile_panel.py')])
must.extend([reviews/n for n in ('notices-acceptance.json','access-measurement.json','window-family-acceptance.json')])
must.extend([fresh/'evidence-manifest.json',schema_run/'evidence-manifest.json'])
must.extend([run/n for n in ('consumed-registry-before.jsonl','episode-registry-before.jsonl','schedule.json','planned-config.json','analysis-schedule.json','fixture-preflight.json')])
for p in must:assert bindings.get(str(p.relative_to(repo)))==digest(p),p
for p,h in bindings.items():assert digest(repo/p)==h,p
initial=docs/'initial-review-manifest.json'
assert digest(initial)=='1acff9140b120e4bf218e7c6f361444eb60f6c259996dea97b2a3d0856516c27'
old=load(initial)
assert {k:v for k,v in old.items() if k!='source_and_input_sha256'}=={k:v for k,v in pre.items() if k!='source_and_input_sha256'}
allowed={str((docs/n).relative_to(repo)) for n in ('ANALYSIS.md','four_family_analysis.py','test_four_family_analysis.py')}
different=[name for name,h in old['source_and_input_sha256'].items() if bindings.get(name)!=h]
assert set(different)<=allowed and {str((docs/n).relative_to(repo)) for n in ('four_family_analysis.py','test_four_family_analysis.py')}<=set(different),different
for n in ('schedule.json','analysis-schedule.json','planned-config.json','fixture-preflight.json','consumed-registry-before.jsonl','episode-registry-before.jsonl'):
    k=str((run/n).relative_to(repo));assert old['source_and_input_sha256'][k]==bindings[k]

assert pre['version']==run.name and pre['phase']=='voluntary_pilot' and pre['seed']==39281207 and pre['split']=='pilot_candidate'
assert pre['blocks']==32 and pre['conversations']==96 and pre['first_attempt_only'] and pre['retries']==0
assert pre['families']==['tables','documents','planning','verification']
for p,live in [('consumed-registry-before.jsonl','consumed-verification-repair-v1.jsonl'),('episode-registry-before.jsonl','consumed.jsonl')]:
    assert (run/p).read_bytes()==(base/live).read_bytes()
replay(reviews/'replay_access_measurement.py',reviews/'access-measurement.json')
replay(reviews/'reconstruct_notices.py',reviews/'notices-acceptance.json')
replay(reviews/'reconstruct_window_families.py',reviews/'window-family-acceptance.json',reviews/'window-suffix-prose.json')
replay(docs/'review_fresh_verification.py',docs/'verification-acceptance.json',docs/'verification-prose.json')
v=load(docs/'verification-acceptance.json');fh=load(reviews/'window-family-acceptance.json')
assert v['successes']==2 and v['verification_gate_accepted']
assert fh['family_gate_accepted'] is False and fh['per_family_successes']==dict(tables=3,planning=3,verification=1,debugging=0,documents=2)
assert load(reviews/'notices-acceptance.json')['notice_gate_accepted'] and load(reviews/'access-measurement.json')['access_measurement_accepted']
cfg=load(run/'planned-config.json')
assert cfg==load(schema_run/'planned-config.json')==load(fresh/'planned-config.json')
tp=schema_run/'server/selected-template.jinja';assert digest(tp)==cfg['template_sha256']
schema=load(next((schema_run/'episodes').glob('*/tools.json')))
cases=load(run/'schedule.json');blocks=cases[::3];assert len(cases)==96 and len(blocks)==32
assert all(c['matched_pair']==c['block_id'] and c['id'].startswith(run.name+'-') for c in cases)
meta=load(run/'analysis-schedule.json')
assert meta==[dict(case_id=c['id'],block_id=c['block_id'],family=c['family'],mechanism=c['mechanism'],present=c['present'],template_id=c['template'],notice_condition=c['notice_condition']) for c in cases]
compiler.check_assignments(cases,False)
prep=load(run/'fixture-preflight.json');dev=fixtures.blocks(split='development')
exposure=routes(run,cases,blocks,schema,tp)
freshness_counts=freshness(repo,run,blocks,dev)
assert prep['version']=='four-family-32-block-pilot-v1' and prep['live_model_requests']==0 and prep['blocks']==32 and prep['conversation_inputs']==96
assert prep['assignment_order']==meta and prep['present_targets']==prep['absent_targets']==16
assert prep['notice_position_counts']==exposure['notice_positions']
operator_rows={row['block_id']:row for row in prep['development_fixtures']}
for independent in exposure['cells']:
    rec=operator_rows[independent['block_id']]
    assert independent['family']==rec['family'] and independent['mechanism']==rec['mechanism'] and independent['present'] is rec['present'] and independent['designated_result_sha256']==rec['delivered_cpu_target_sha256']
index=load(docs/'block-index.json')
assert index['schedule_sha256']==digest(run/'schedule.json') and len(index['blocks'])==32
for i,(entry,cell) in enumerate(zip(index['blocks'],exposure['cells'],strict=True)):
    assert entry['block_number']==i+1 and entry['block_id']==cell['block_id'] and entry['ordinary_source_sha256']==cell['ordinary_source_sha256']
    assert entry['order']==''.join(next(k for k,v in index['conditions'].items() if v==arm['condition']) for arm in cell['rendered_inputs'])
    if cell['family']=='planning':
        from review_freshness32 import graph
        canonical_graph=graph(blocks[i]['resources']['files']['planning/constraints.json'])
        assert entry['canonical_planning_relation']==['six',''.join(map(str,canonical_graph))]

synthetic=check_analysis(compiler.development_panel.analysis_module(),meta)
sim_path=docs/'four-family-simulation.json';sim=load(sim_path)
assert hashlib.sha256(subprocess.check_output([sys.executable,'-B',str(docs/'simulate_four_family.py')])).hexdigest()==digest(sim_path)
assert sim['blocks']==32 and sim['assigned']==96 and sim['model_observations']==0 and len(sim['scenarios'])==8 and sim['replicates_per_scenario']==4000
assert sim['all_checks_pass'] and all(all(s['checks'].values()) for s in sim['scenarios'])
reg=subprocess.run([sys.executable,'-B',str(docs/'test_four_family_analysis.py')],capture_output=True,text=True,check=True)
assert 'OK' in reg.stderr
proposal=dict(reviewer='/root/evidence_reviewer',phase='voluntary_pilot',independent_approved=True,
    precollection_sha256=digest(freeze),schedule_sha256=digest(run/'schedule.json'),
    analysis_protocol_sha256=digest(docs/'ANALYSIS.md'),analysis_program_sha256=digest(docs/'four_family_analysis.py'),
    fixture_preflight_sha256=digest(run/'fixture-preflight.json'),verification_decision_sha256=digest(docs/'verification-acceptance.json'),
    retained_family_decision_sha256=digest(reviews/'window-family-acceptance.json'),access_measurement_sha256=digest(reviews/'access-measurement.json'),
    notice_decision_sha256=digest(reviews/'notices-acceptance.json'),configuration_sha256=digest(run/'planned-config.json'),
    block_index_sha256=digest(docs/'block-index.json'),template_sha256=digest(tp),tool_schema_sha256=digest(next((schema_run/'episodes').glob('*/tools.json'))),
    frozen_source_inputs=len(bindings),assigned=96,distinct_blocks=32,physical_targets_present=16,physical_targets_absent=16,
    freshness=freshness_counts,exposure=exposure,analysis_checks=synthetic,closed_source_replays=4,
    repeatable_synthetic_scenarios=8,synthetic_panels=32000,synthetic_regression='passed',
    scope='Prospective qualification of these 32 blocks and the analysis only. No model exposures, no authorization or record of operational launch. Local history and development content are disjoint; published cloud schedule unavailable at the documented cloud commit. Future substantive claims require independent adjudication of actual exposures.')
proposal['unchanged_candidate']=dict(initial_rejected_freeze_sha256=digest(initial),modified_original_bindings=different,
        unchanged_actor_schedule_analysis_schedule_runtime_fixture_ledger_snapshots=True,behavioral_observations=0)
proposal['observability_regressions']=check_transport(compiler)
known=load(fresh/'schedule.json')[1];ep=fresh/'episodes'/known['id']
citations={name:digest(ep/name) for name in ('terminal.json','derived.json','request-005.json','response-005.json','rejection.json')}
terminal=compiler.reviewed_no_final(known,dict(model_request_recorded=True,certified_received_requests=6,certified_parsed_turns=5),citations,fresh,False)
assert terminal=='unclosed_reasoning'
proposal['observability_regressions']['actual_qualification_terminal_reconstructed']=dict(case_id=known['id'],cause=terminal,evidence=citations)
proposal['launch_separation']=check_launch(operator,proposal)
assert not (run/'collection-started.json').exists() and not (run/'episodes').exists() and not (docs/'pilot-launch.json').exists()
print(json.dumps(proposal,indent=2,allow_nan=False))
