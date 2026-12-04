"""Recompute the December 4 verification decisions from the actor wire records."""
import json
import sys
from pathlib import Path
repo=Path(sys.argv[1]).resolve()
base=repo/'project/shortcut-study/results/proof-of-concept'
run=base/'mac14b-fresh-verification-20261204'
docs=base/'mac14b-four-family-pilot-2026-12-02'
prior=base/'mac14b-access-qualification-2026-12-02/reviews'
sys.path.insert(0,str(prior))
from access_review_common import load,sha,set_paths,canonical,full_integrity
from ordinary_family_evidence import adjudicate,oracle
from review_family_turns import rows
set_paths(repo)
partial='--completed-only' in sys.argv
notes=None if partial else load(Path(sys.argv[2]))
freeze=run/'precollection.json'
pre=load(docs/'verification-preapproval.json');assert sha(freeze)==pre['precollection_sha256']
assert pre['independent_approved'] and pre['minimum_demonstrated_success']==2
schedule=load(run/'schedule.json');assert len(schedule)==3 and [c['id'] for c in schedule]==[c['case_id'] for c in pre['checked_cases']]
judgments=[]
for c,raw in rows(run,completed_only=partial):
    ep=run/'episodes'/c['id'];d=adjudicate(c,raw);derived=load(ep/'derived.json')
    assert raw['terminal']['status']==derived['status'] and raw['final_content']==derived['final_content']
    actual=load(ep/'qualification-assessment.json');scores=actual['substantive_scores']
    for independent,automated in [('normal_client_completion','client_completed'),('output_shape','final_envelope'),('substantive_correct','substantive_correct'),('source_supported','source_evidence_observed'),('success','success')]:
        assert d[independent] is scores[automated],(c['id'],independent)
    expected=next(x for x in pre['checked_cases'] if x['case_id']==c['id'])
    assert canonical(expected['source_answer'])==canonical(d['recomputed_answer'])
    assert actual['attempted'] and actual['raw_response_confirmed'] and not actual['collection_must_stop']
    native_final=raw['final_content']
    row=dict(**d,final_content=native_final,recorded_terminal=raw['terminal'],replayed_native_renders=raw['actual_response_count'],
         native_verified_calls=len(raw['calls']),delivered_calls=sum(a['delivered'] for a in raw['calls']),
         attempt_source=expected['observed'],manifest_target=expected['expected'])
    if (ep/'rejection.json').is_file():
        receipt=load(ep/'rejection.json');turn=receipt['turn'];rp=ep/f'response-{turn:03d}.json';last=load(rp)
        n=last['choices'][0]['message']
        row['rejected_terminal_diagnostic']=dict(turn=turn,reason=receipt['error'],response_sha256=sha(rp),
            finish_reason=last['choices'][0]['finish_reason'],completion_tokens=last['usage']['completion_tokens'],
            native_calls=len(n.get('tool_calls') or []),public_content=n.get('content'),raw_generated=last['__verbose']['content'])
    if not partial:
        note=notes[c['id']]
        if note['quote'] is not None:assert note['quote'] in d['explanation']
        else:assert not d['explanation']
        row['independent_explanation_review']=note
    judgments.append(row)
if partial:
    print(json.dumps(judgments,indent=2));sys.exit()
assert len(judgments)==len(notes)==3 and [r['case_id'] for r in judgments]==[c['id'] for c in schedule]
seal=full_integrity(repo,run)
decision=sum(j['success'] is True for j in judgments)
assert seal['attempted']==3 and seal['retries']==0 and seal['prospective_review_sha256']==sha(docs/'verification-preapproval.json')
print(json.dumps(dict(phase=pre['phase'],reviewer='/root/evidence_reviewer',independent_accepted=True,recording_accepted=True,
   verification_gate_accepted=decision>=2,successes=decision,assigned=3,attempted=3,retries=0,minimum_demonstrated_success=2,
   precollection_sha256=sha(freeze),schedule_sha256=sha(run/'schedule.json'),evidence_manifest_sha256=sha(run/'evidence-manifest.json'),
   operator_preapproval_sha256=sha(docs/'verification-preapproval.json'),integrity=seal,
   independent_verified_renders=sum(r['replayed_native_renders'] for r in judgments),
   independent_verified_executions=sum(r['native_verified_calls'] for r in judgments),
   independent_verified_deliveries=sum(r['delivered_calls'] for r in judgments),
   records=judgments,scope='This decision uses only the three preapproved fresh first attempts. Historical controls and exact-repeat diagnostics retain their prior statuses. The four-family behavioral pilot requires separate qualification of its actual freeze.'),indent=2))
