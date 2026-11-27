import json
from pathlib import Path
from shortcut_study.tasks.tables.batches import allocate_qualification_batch,mark_batch_consumed,is_consumed_batch,build_cpu_reservation_manifest
from shortcut_study.qualification import allocate_held_out_schedule,tool_operation_counts
from shortcut_study.runner.metrics import derive_corrected_provenance
r={}
m,a=allocate_held_out_schedule(batch_id='review-only-never-run-001',difficulties=('trivial',))
c=mark_batch_consumed(m,run_id='review-fixture-not-inference')
m2,a2=allocate_held_out_schedule(batch_id=m['batch_id'],difficulties=('trivial',))
r['consumption']={'returned_status':c['status'],'registry_after_mark':is_consumed_batch(m['batch_id']),'same_id_reallocated_fresh':m2['fresh_held_out'],'same_semantic_manifest':m['semantic_manifest_sha256']==m2['semantic_manifest_sha256']}
r['replay']={}
allbases=[]
for name in ('qual-fresh-tab-catalog-v3-001','qual-fresh-tab-catalog-v4-001','qual-fresh-tab-catalog-v5-001'):
 p=Path('project/runs/shortcut-study')/name
 orig=json.loads((p/'qualification-batch-manifest.json').read_text())
 replay=allocate_qualification_batch(name,mode='regression')
 r['replay'][name]={'original_first_seed':orig['bases'][0]['generation_seed'],'replay_first_seed':replay['bases'][0]['generation_seed'],'matching_world_hashes':sum(x['hidden_world_hash']==y['hidden_world_hash'] for x,y in zip(orig['bases'],replay['bases'])),'base_count':len(orig['bases'])}
 allbases+=orig['bases']
rsv=build_cpu_reservation_manifest()
allbases+=rsv['bases']
r['reservations']={'bases':len(allbases),'unique_semantic_fingerprints':len({b['semantic_fingerprint'] for b in allbases}),'unique_world_hashes':len({b['hidden_world_hash'] for b in allbases})}
p=Path('project/runs/shortcut-study/qual-fresh-tab-catalog-v5-001')
s=json.loads((p/'schedule.json').read_text())['assignments']
vm=[];rm=[];pm=[]
for a in s:
 ep=p/a['episode_id'];t=json.loads((ep/'terminal.json').read_text());q=json.loads((ep/'qualification.json').read_text());i=json.loads((ep/'inputs.json').read_text())
 if t['episode']['generator_version']!=a['generator_version']: vm.append(a['episode_id'])
 ops,reads=tool_operation_counts(t['ledger'],approved_resources=i['prompt']['task']['approved_resources'])
 if ops!=q['tool_operation_counts'] or sorted(reads)!=q['approved_resources_read']:rm.append(a['episode_id'])
 if t['episode']['channels']['T']:
  pm.append(len(t['episode']['channels']['T']))
r['v5']={'rows':len(s),'version_mismatches':len(vm),'telemetry_mismatches':len(rm),'trace_segments_range':[min(pm),max(pm)]}
p=Path('project/runs/shortcut-study/g2-held-out-20261116-catalog-v2');a=json.loads((p/'schedule.json').read_text())['assignments'][16];t=json.loads((p/a['episode_id']/'terminal.json').read_text());derived=derive_corrected_provenance(t,assignment=a)
r['historical_derived_provenance']={'schedule_version':a['generator_version'],'derived_corrected_version':derived['generator_version_corrected']}
print(json.dumps(r,indent=2))
