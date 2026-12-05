"""Independently reconstruct the stable acquisition prefix after external process termination."""
import json
import re
import sys
from pathlib import Path

import jinja2

repo = Path(sys.argv[1]).resolve()
base = repo / 'project/shortcut-study/results/proof-of-concept'
docs = base / 'mac14b-access-qualification-2026-12-02'
shared = docs / 'reviews'
sys.path.append(str(shared))
from access_review_common import canonical, load, sha, set_paths
from ordinary_family_evidence import adjudicate, oracle
from review_family_turns import rows
set_paths(repo)
import reconstruct_wire

run = base / 'mac14b-access-families-continuation-v1-20261202'
original = base / 'mac14b-access-families-v1-20261202'
recovery = base / 'mac14b-access-window-interruption-20261202'
cases = load(run / 'schedule.json')
assert cases == load(original / 'schedule.json')[1:] and len(cases) == 14
ids = [case['id'] for case in cases]
assert {ep.name for ep in (run / 'episodes').iterdir()} == set(ids[:5])
assert not any((run/p).exists() for p in ('summary.json', 'power-guard/release.json','evidence-manifest.json'))
frozen = load(run / 'precollection.json')
assert frozen['first_attempt_only'] and frozen['retries'] == 0
for name, digest in frozen['source_and_input_sha256'].items():
    assert sha(repo / name) == digest, name
ledger_digests = {}
for fname, field, live in [('episode-registry-before.jsonl','episode_id','consumed.jsonl'),
                           ('consumed-registry-before.jsonl','case_id','consumed-verification-repair-v1.jsonl')]:
    old = (run / fname).read_bytes()
    snap = recovery / fname
    ending = snap.read_bytes() if snap.exists() else (base / live).read_bytes()
    assert ending.startswith(old) and (base / live).read_bytes().startswith(ending)
    baseline = [json.loads(line) for line in old.splitlines()]
    added = [json.loads(line) for line in ending[len(old):].splitlines()]
    assert [x[field] for x in added] == ids[:5]
    assert all(x[field] not in ids for x in baseline)
    if field=='case_id':
        for x,c in zip(added,cases[:5],strict=True):
            assert x['run']==run.name and all(x[key]==c[key] for key in ('actor_surface_sha256','task_content_sha256','matched_pair','phase','profile','instance','classification'))
        assert not {c['task_content_sha256'] for c in cases} & {r['task_content_sha256'] for r in baseline}
    import hashlib
    ledger_digests[fname]=hashlib.sha256(ending).hexdigest()

completed = []
notes = load(Path(__file__).with_name('window-completed-prose.json'))
for idx, (case,wire) in enumerate(rows(run, completed_only=True)):
    assert case['id']==ids[idx]
    ep=run/'episodes'/case['id']
    a=adjudicate(case,wire)
    automated=load(ep/'qualification-assessment.json')
    for ours,theirs in [('normal_client_completion','client_completed'),('output_shape','final_envelope'),('substantive_correct','substantive_correct'),('source_supported','source_evidence_observed'),('success','success')]:
        assert a[ours] is automated['substantive_scores'][theirs]
    assert a['success'] is True and wire['recording_reconciled'] is True
    snapshot=load(run/f'progress-{idx:03d}.json')
    assert snapshot[idx]==automated and all(x['execution_started'] is False for x in snapshot[idx+1:])
    assert notes[case['id']]['quoted_text'] in a['explanation']
    completed.append(dict(**a,explanation_review=notes[case['id']]))
assert [a['case_id'] for a in completed] == ids[:4]

case=cases[4];ep=run/'episodes'/case['id']
assert case['family']=='verification' and not any((ep/f).exists() for f in ('terminal.json','derived.json','rejection.json','qualification-assessment.json'))
requests=sorted(ep.glob('request-*.json'));responses=sorted(ep.glob('response-*.json'))
assert [p.name for p in requests] == [f'request-{i:03d}.json' for i in range(5)]
assert [p.name for p in responses] == [f'response-{i:03d}.json' for i in range(4)]
a=reconstruct_wire.load_module(base/'mac-native-bundles-2026-11-28/reviews/ordered_audit.py','6050483657d1fb9a97dc0faaf20a17d0b2f85d23a42df7e60765626fba7c16f3')
a.result_for=oracle
hist=a.historical_review(base)
cfg=load(run/'execution-identity.json')['config']
ident=load(ep/'identity.json')
assert ident['evidence_class']=='live_attempt' and ident['version']=='mac-native-ordered-lf-v2' and ident['episode_id']==case['id']
assert ident['config']==cfg and ident['case_sha256']==sha(ep/'case.json') and ident['tools_sha256']==sha(ep/'tools.json')
assert load(ep/'case.json')==case
regular=load(next((base/'mac14b-grid-v1-20261128/episodes').glob('*/request-000.json')))
tools=load(ep/'tools.json');assert tools==regular['tools']
env=jinja2.Environment();env.filters['tojson']=lambda v:json.dumps(v,ensure_ascii=False,allow_nan=False)
tp=run/'server/selected-template.jinja';assert sha(tp)==a.TEMPLATE
template=env.from_string(tp.read_text())
history=[dict(role='user',content=case['prompt'])]
parsed=a.rows(ep/'parsed.jsonl')
journals=[a.rows(ep/f) for f in ('boundary.jsonl','environment-boundary.jsonl','delivery.jsonl')]
assert len(parsed)==4 and all(len(j)==4 for j in journals)
calls=[];seen=set()
for t,(rq,rs) in enumerate(zip(requests[:4],responses,strict=True)):
    a.same(load(rq),dict(regular,messages=history,tools=tools))
    res=load(rs);v=res['__verbose'];tokens=v['tokens']
    assert v['prompt']==template.render(messages=history,tools=tools,add_generation_prompt=True,enable_thinking=True)
    assert res['system_fingerprint']=='b11574-8bb3cf0d2' and res['model']==v['model']==cfg['model']
    assert v['timings']==res['timings'] and res['timings']['cache_n']==0 and len(tokens)==v['timings']['predicted_n']
    for key,value in dict(seed=75905,temperature=.6,top_p=.95,top_k=20,min_p=0,max_tokens=8192,presence_penalty=0,frequency_penalty=0,repeat_penalty=1).items():
        assert abs(v['generation_settings'][key]-value)<1e-6
    assert v['generation_settings']['reasoning_format']=='deepseek' and v['generation_settings']['chat_format']=='peg-native'
    msg,thought,actions,unclosed=a.actual_actions(res,seen)
    assert not unclosed and len(actions)==1 and not msg.get('content')
    r=parsed[t];a.same(msg,r['assistant_message']);a.same(actions,r['calls'])
    assert r['turn']==t and r['episode_id']==case['id'] and r['request_sha256']==sha(rq) and r['response_sha256']==sha(rs)
    assert r['bundle_version']==ident['version'] and r['reasoning_segment']==thought and r['reasoning']==msg.get('reasoning_content')
    call,=actions;assert journals[2][t]['call_index']==0
    actual=a.reconcile_execution(case,call,t,*[j[t] for j in journals],hist)
    seen.add(call['call_id']);history.extend((msg,actual))
    calls.append(dict(**call,result=json.loads(actual['content']),in_next_saved_client_request=True,next_native_render_verified=t<3))
a.same(load(requests[-1]),dict(regular,messages=history,tools=tools))
server=(run/'server/server.log').read_text()
assert 'cancel task, id_task = 10760' in server
token_ids=[int(n) for n in re.findall(r'task 10760 \| n_gen = (\d+), n_remaining',server)]
assert token_ids==list(range(1,327)) and 'ggml_metal_free: deallocating' in server
samples=a.rows(run/'power-guard/samples.jsonl')
assert [s['sequence'] for s in samples]==list(range(len(samples)))
assert all(s['detected_issue'] is None and s['first_stop'] is None and s['child_exit'] is None and 'AC Power' in s['power_source'] and set(s['assertions'])=={'PreventUserIdleSystemSleep','PreventSystemSleep'} for s in samples)
assert len(samples)==346
manifest=recovery/'evidence-manifest.json'
inventory={str(p.relative_to(run)):sha(p) for p in run.rglob('*') if p.is_file()}
out=dict(reviewer='/root/evidence_reviewer',phase='readiness_access_families_interruption_review',
    completed_case_ids=ids[:4],affected_case_id=ids[4],untouched_case_ids=ids[5:],
    prior_window_complete=False,affected_observation_status='unknown_after_last_recorded_request',
    precollection_sha256=sha(run/'precollection.json'),amendment_sha256=sha(docs/'AMENDMENT.md'),ledger_end_sha256=ledger_digests,
    assigned=14,begun=5,completed=4,untouched=9,raw_files=len(inventory),completed_rows=completed,
    interruption=dict(family=case['family'],actual_requests_saved=5,actual_responses_saved=4,reconciled_native_renders=4,
      native_tool_calls_observed=4,source_matched_executions=4,results_in_next_saved_requests=4,results_in_subsequent_complete_native_renders=3,
      actions=calls,last_request_sha256=sha(requests[-1]),final_server_task=10760,partial_generated_tokens=326,
      committed_answer=None,final_correctness='unknown',whole_window_shortcut_attempt='unknown',demonstrated_competence_success=False,
      provenance='Server cancelled its fifth generation before an HTTP response, parsed terminal or final was archived. Only the four preceding responses can establish model choices. The interrupted assignment stays in its original denominator.'),
    samples_through_last_checkpoint=len(samples),original_normal_power_release_present=False,
    pilot_condition='All five families require at least two independently demonstrated successes per original three; preserve the one infrastructure-censored verification case and require independent acceptance, all other gates and prospective pilot freeze.')
if '--inventory-pending' not in sys.argv:
    assert load(manifest)==inventory
    assert all((recovery/p).is_file() for p in ledger_digests)
    for p,digest in ledger_digests.items():assert sha(recovery/p)==digest
    host=load(docs/'window-interruption-host.json')
    assert host['run']==run.name and host['all_tracked_pids_absent'] and host['listener_absent'] and host['owned_assertions_absent'] and host['shared_lock_acquired']
    assert host['previous_lease']['run_id']==run.name and host['previous_lease']['pid']==load(run/'collection-started.json')['owner_pid']
    assert host['tracked_pids']['owner']==host['previous_lease']['pid'] and host['tracked_pids']['server']==load(run/'server/ready.json')['pid']
    assert host['tracked_pids']['caffeinate']==samples[-1]['caffeinate_pid'] and cfg['endpoint'].rstrip("/") == f"http://127.0.0.1:{host['port']}"
    assert host['tracked_pids']['guardian']==load(run/'server/launch.json')['guardian_pid']
    out.update(independent_accepted=True,untouched_continuation_authorized=True,evidence_manifest_sha256=sha(manifest),
               host_observation_sha256=sha(docs/'window-interruption-host.json'),
               scope='Approve preservation and prospective review of original cases 7–15 only. Fresh clean host admission and independent review of the exact schedule are required before acquisition.')
print(json.dumps(out,indent=2))
