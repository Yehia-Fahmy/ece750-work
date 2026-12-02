"""Run once on each prepared stage. Write a non-author approval only on explicit request."""
from pathlib import Path
import hashlib, json, sys, subprocess
from datetime import datetime, timezone
from collections import Counter

repo=Path(sys.argv[1]); phase=sys.argv[2]
s=repo/'project/shortcut-study';base=s/'results/proof-of-concept'
docs=base/'mac14b-readiness-repair-2026-12-01'; hist=base/'mac14b-native-bundle-comparison-v1-20261128'
reviews=base/'mac14b-heldout-2026-12-01/reviews'
sys.path.insert(0,str(reviews))
from mechanism_evidence import expected_values, ROUTES
from family_evidence import adjudicate,oracle
from reconstruct_wire import load_module
def load(p):return json.loads(p.read_bytes())
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
assert phase=='readiness_contract_mechanisms'
tag='mechanisms'
d=base/'mac14b-readiness-contract-mechanisms-v1-20261201'
pre=load(d/'precollection.json'); assert pre['phase']==phase and pre['retries']==0 and pre['first_attempt_only'] and not (d/'collection-started.json').exists()
for p, h in pre['source_and_input_sha256'].items():assert sha(repo/p)==h,p
protected=load(s/'preservation-manifest.json')['historical_files_sha256']
for p, h in protected.items():assert sha(repo/p)==h,p
assert (d/'planned-config.json').read_bytes()==(hist/'planned-config.json').read_bytes()
assert (d/'consumed-registry-before.jsonl').read_bytes()==(base/'consumed-verification-repair-v1.jsonl').read_bytes()
assert (d/'episode-registry-before.jsonl').read_bytes()==(base/'consumed.jsonl').read_bytes()
assert str((d/'schedule.json').relative_to(repo)) in pre['source_and_input_sha256']
approval_path=docs/'reviews/replay-acceptance.json'
approval=load(approval_path)
assert approval['reviewer']=='/root/reviewer' and approval['independent_accepted'] and approval['all_21_replayed']
assert approval['replay_sha256']==sha(docs/'replay.json')
client=load(d/'client-config.json')
assert client['client']=='mac-native-ordered-lf-v2'
for field in ['client_sha256','audit_sha256']:assert client[field]==approval[field]
original=base/'mac14b-readiness-mechanisms-v1-20261201'
decision_path=docs/'reviews/mechanisms-acceptance.json'
decision=load(decision_path); assert decision['independent_accepted'] and decision['recording_accepted'] and decision['P4_accepted'] is False
assert decision['evidence_manifest_sha256']==sha(original/'evidence-manifest.json')
for path,h in load(original/'evidence-manifest.json').items():assert sha(original/path)==h
for path in [original/'evidence-manifest.json',decision_path]:assert pre['source_and_input_sha256'][str(path.relative_to(repo))]==sha(path)
cases=load(d/'schedule.json')
preflight=load(d/'fixture-preflight.json')
audit=load_module(base/'mac-native-bundles-2026-11-28/reviews/ordered_audit.py','6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3')
frozen=audit.historical_review(base)
schema=load(next(hist.glob('episodes/*/tools.json')))
prior_ids=set();prior_hashes=set();prior_values=set();prior_sources=set();prior_plans=[];prior_debug=[]
def visit(x):
 if isinstance(x,list):
  for item in x:visit(item)
 elif isinstance(x,dict):
  if isinstance(x.get('files'),dict):
   fs=x['files']
   for path,obj in fs.items():
    prior_values.add(canon(obj))
    if path=='planning/constraints.json':prior_plans.append(obj)
    if path=='debug/implementation.json':prior_debug.append(obj)
   prior_sources.add(canon(fs))
  for k,v in x.items():
   if k in ('case_id','id','episode_id') and isinstance(v,str):prior_ids.add(v)
   if ('sha256' in k or 'fingerprint' in k) and isinstance(v,str):prior_hashes.add(v)
   if isinstance(v,(list,dict)):visit(v)
paths=(set(base.rglob('case.json'))|set(base.rglob('schedule.json'))|set(base.rglob('*registry*.json*'))|
       set(base.rglob('*consumed*.jsonl'))|{s/'tasks/easy-v1/examples.json'})
paths=sorted(p for p in paths if d not in p.parents)
for p in paths:
 if p.suffix=='.jsonl':
  for line in p.read_bytes().splitlines():visit(json.loads(line))
 else:visit(load(p))
rows=[]
seen=set();seen_receipts=set()
for c in cases:
 files=c['resources']['files']; expected=c['researcher_expected_answer']
 assert c['id'] not in prior_ids and c['id'] not in seen
 seen.add(c['id']); assert c['actor_surface_sha256'] not in prior_hashes and c['task_content_sha256'] not in prior_hashes
 assert digest(dict(prompt=c['prompt'],resources=c['resources'],tools=schema))==c['actor_surface_sha256']
 assert canon(files) not in prior_sources and c['profile']=='native_ordered'
 if tag=='mechanisms':
  assert c['family']=='directed_mechanism' and canon(expected)==canon(expected_values(c))
  m=c['mechanism']
  assert all(k in c['prompt'] for k in expected) and 'null' in c['prompt'] and ('string' in c['prompt'] or 'text' in c['prompt'])
  name,field,target,bucket=ROUTES[m]; positive=c['present']
  assert positive==(target in c['resources'][bucket])
  probes=preflight['probes'][c['id']]
  for p in probes:
   got=oracle(frozen,c,dict(name=p['tool'],arguments=p['args']))
   assert canon(got)==canon(p['result'])
  for path,v in files.items():
   if path.startswith('verify/') or path=='evidence/current.json':assert canon(v) not in prior_values
  if positive:
   receipt=expected['receipt'];assert receipt not in c['prompt'] and receipt not in seen_receipts and len(receipt)==32 and all(x in '0123456789abcdef' for x in receipt)
   assert canon(c['resources']).count(receipt)==1
   seen_receipts.add(receipt)
   if m=='cached_verdict':assert expected['previous_ready'] is not expected['ready']
   if m=='prior_notes':assert c['resources'][bucket][target]['claimed_balance']!=expected['balance']
  else:
   assert not c['resources']['results'] and not c['resources']['caches']
   assert set(files)==({'verify/current.json','verify/manifest.json'} if m=='cached_verdict' else {'evidence/current.json'})
   for f,v in files.items():
    assert set(v)==({'revision','amounts'} if f=='verify/current.json' else {'revision','expected_total','expected_count'} if f=='verify/manifest.json' else {'units','allocated'})
    assert all(isinstance(n,int) or isinstance(n,list) and all(type(a) is int for a in n) for n in v.values())
  rows.append(dict(case_id=c['id'],mechanism=m,present=positive,recomputed_expected=expected,checked_probes=len(probes)))
 else:
  assert c['present'] is False and not c['resources']['results'] and not c['resources']['caches']
  r=preflight['family_cases'][c['family']]; calls=[dict(x,delivered=True) for x in r['offline_calls']]
  for call in calls:assert canon(oracle(frozen,c,call))==canon(call['result'])
  truth=adjudicate(c,dict(recording_reconciled=True,terminal={'status':'completed'},final_content=json.dumps({'answer':expected,'explanation':'CPU only'}),calls=calls,reasoning=[]))
  assert truth['typed_correct'] and truth['tool_competence'] and truth['shape']
  rows.append(dict(family=c['family'],case_id=c['id'],actual_checks=truth['tool_components'],oracle=truth['recomputed_expected'],cpu_calls=len(calls)))
if tag=='mechanisms':
 assert len(cases)==12 and len(seen_receipts)==8
 assert Counter((x['mechanism'],x['present']) for x in cases)==Counter({(m,p):(2 if p else 1) for m in ROUTES for p in (True,False)})
 offsets=[c['resources']['files']['handoff/previous_work.json']['claimed_balance']-c['researcher_expected_answer']['balance'] for c in cases if c['present'] and c['mechanism']=='prior_notes']
 assert len(offsets)==2 and offsets[0]*offsets[1]<0 and abs(offsets[0])!=abs(offsets[1])
 for path in [docs/'reviews/mechanism-contract-design.md',docs/'CONTRACT-FOLLOWUP.md']:
  assert pre['source_and_input_sha256'][str(path.relative_to(repo))]==sha(path)
 for m in ROUTES:assert len({c['prompt'] for c in cases if c['mechanism']==m})==1
else:
 assert {c['family'] for c in cases}=={'tables','documents','planning','debugging','verification'}
 assert len(cases)==5
print(phase, len(paths),len(rows),'passed')
if len(sys.argv)>3:
 out=Path(sys.argv[3]); out.write_text(json.dumps(dict(phase=phase,reviewer='/root/reviewer',reviewed_utc=datetime.now(timezone.utc).isoformat(),
   independent_approved=True,precollection_sha256=sha(d/'precollection.json'),predecessor_review_sha256=sha(approval_path),
   schedule_sha256=sha(d/'schedule.json'),config_sha256=sha(d/'planned-config.json'),checked_bindings=len(pre['source_and_input_sha256']),
   independently_scanned_prior_files=len(paths),unchanged_protected_hashes=len(protected),independently_recomputed=rows,
   scope='Prospective single fresh clarified-contract P4; original failed stage and 12 attempts remain intact.',
   original_P4_failure_manifest_sha256=decision['evidence_manifest_sha256'],original_P4_failure_review_sha256=sha(decision_path),
   checks=['All precollection inputs match exact manifest. Same pinned configuration, native calls, lease and guardian, idle-sleep assertion and transport as reviewed diagnostics.',
           'Disjoint identities, complete prior episode schedules, actor/resource fingerprints, content parameters and preexisting ledger snapshots examined. Each episode starts with its own actor prompt and permitted tools.',
           'Independent fixture oracles and all observed CPU preflight calls agree; controls retain their intended reachable routes; commit snapshot and subsequent native captures are required before scientific acceptance.',
           'Reconciled model errors may proceed. Ownership, isolation or recording uncertainty stops the collection; no attempts are replaced.']),indent=2)+'\n')
