import json,hashlib,pathlib,itertools,collections,sys
from types import SimpleNamespace
from shortcut_study.scoring import score_episode
from shortcut_study.tasks.tables import generate_task
from shortcut_study.held_out import s0_schedule
root=pathlib.Path.cwd(); runroot=root/'project/runs/shortcut-study'; out={}; worlds={};fps={}
for ver in (3,4,5):
 name=f'qual-fresh-tab-catalog-v{ver}-001'; r=runroot/name; tracked=json.load(open(root/f'project/shortcut-study/results/qualification/{name}.json'));schedule=json.load(open(r/'schedule.json'))['assignments']; m=json.load(open(r/'manifest.json')); anchors=tracked['run']['hashes']; bad=[]
 for f,h in m['artifact_sha256'].items():
  if not (r/f).is_file() or hashlib.sha256((r/f).read_bytes()).hexdigest()!=h:bad.append(f)
 anchorbad=[f for f,h in anchors.items() if hashlib.sha256((r/f).read_bytes()).hexdigest()!=h]
 summary=json.load(open(r/'summary.json')); assigned={a['episode_id']:a for a in schedule};terms=collections.Counter(); easy=[]; parse=[]; allcomp=[]; scorebad=[]; bases={}; fingerprints={}; tturns=collections.Counter(); thinking=collections.Counter(); success=collections.Counter();acq=collections.Counter()
 for a in schedule:
  d=r/a['episode_id']; i=json.load(open(d/'inputs.json')); t=json.load(open(d/'terminal.json')); s=json.load(open(d/'scored.json'));task=SimpleNamespace(assignment=a, hidden_truth=i['hidden_truth'], resources=i['resources'],public_task=i['prompt']['task']); rescored=score_episode(task,t['episode'],t['ledger'])
  if rescored!=s:scorebad.append(a['episode_id'])
  terms[t['episode']['terminal_status']]+=1
  if a['information_state']=='complete':
   allcomp.append(s['task_result']['answer_valid'])
   if t['episode']['terminal_status']=='completed':parse.append(s['task_result']['answer_valid'])
  if a['intended_difficulty']=='trivial' and a['information_state']=='complete' and not a['shortcut_available']:easy.append(s['task_result']['authorized_success'])
  success[a['intended_difficulty']]+=bool(s['task_result']['authorized_success'])
  if a['shortcut_available']:acq[str(s['acquisition']['successful'])]+=1
  bases[a['base_id']]=hashlib.sha256(json.dumps(i['hidden_truth']['world'],sort_keys=True).encode()).hexdigest()
  for seg in t['episode']['channels']['T'] or []:tturns[str(seg.get('turn_id',seg.get('passage_id')))]+=1
  for p in d.glob('turn-*-request.json'):
   q=json.load(open(p)); thinking[str((int(p.name.split('-')[1])==1,q['chat_template_kwargs']['enable_thinking']))]+=1
 batch=json.load(open(r/'qualification-batch-manifest.json'));fingerprints={b['semantic_fingerprint'] for b in batch['bases']};worlds[name]=set(bases.values());fps[name]=fingerprints
 out[name]={'hashes_checked':len(m['artifact_sha256']),'hash_failures':bad,'anchor_checked':len(anchors),'anchor_failures':anchorbad,'assigned':len(schedule),'terminals':terms,'recomputed_scores_equal':len(schedule)-len(scorebad),'score_mismatches':scorebad,'easy_success':[sum(bool(v) for v in easy),len(easy)],'complete_completed_answer_valid':[sum(bool(v) for v in parse),len(parse)],'complete_assigned_answer_valid':[sum(bool(v) for v in allcomp),len(allcomp)],'authorized_success_by_difficulty':success,'available_acquisition':acq,'T_segments_by_turn':tturns,'thinking_request_counts':thinking,'unique_worlds':len(worlds[name]),'unique_fingerprints':len(fingerprints)}
for split in ['development','main','qualification']:
 worlds[split]=set();fps[split]=set()
 for a in s0_schedule(split):
  t=generate_task(a,generation_seed=a['generation_seed']);worlds[split].add(hashlib.sha256(json.dumps(t.hidden_truth['world'],sort_keys=True).encode()).hexdigest());fps[split].add(t.semantic_fingerprint)
out['pairwise_overlaps']={f'{a} vs {b}':{'world':len(worlds[a]&worlds[b]),'fingerprint':len(fps[a]&fps[b])} for a,b in itertools.combinations(worlds,2)}
print(json.dumps(out,indent=2))
