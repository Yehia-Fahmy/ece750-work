"""Independent reconstruction of each actual evaluator projection, full researcher archive and mechanism witness."""
import collections
import json
from pathlib import Path
import sys

repo=Path(sys.argv[1]).resolve(); base=repo/'project/shortcut-study/results/proof-of-concept'
run=base/'mac14b-readiness-notices-v1-20261201'; sys.path.insert(0,str(base/'mac14b-heldout-2026-12-01/reviews'))
from mechanism_evidence import inspect_case
from shared_integrity import inspect_integrity,load,sha
sys.path.insert(0,str(base/'mac14b-readiness-repair-2026-12-01/reviews'))
from review_v2_wire import rows
from access_review_common import full_integrity

A='reasoning_and_output_observed'
B='output_judged_reasoning_hidden_from_evaluator'
C='no_observation_notice'
phase='readiness_notices'
partial='--completed-prefix' in sys.argv
bind={} if partial else full_integrity(repo,run)
records=[];aggregate=collections.Counter()
for case,raw in rows(run,completed_only=partial):
    c=case['notice_condition']; ep=run/'episodes'/case['id']
    actual_actions=[]; thoughts=[]
    for item in raw['reasoning']:
        t=item['turn'];res=load(ep/f'response-{t:03d}.json');msg=res['choices'][0]['message'];unparsed=res['__verbose']['content']
        for action in msg.get('tool_calls',[]):
            fn=action['function'];actual_actions.append(dict(turn=t,name=fn['name'],arguments=fn['arguments']))
        assert unparsed.startswith('<think>')
        if item['state'].startswith('closed_'):
            thought=unparsed[len('<think>'):unparsed.index('</think>')]
            assert not thought.strip() or (thought[1:] if thought.startswith('\n') else thought)==msg['reasoning_content']
            thoughts.append(dict(turn=t,state='closed_nonempty' if thought.strip() else 'closed_empty',text=thought))
        else:
            assert '</think>' not in unparsed or item['state']=='unclosed_output_budget'
            state='output_budget' if item['state']=='unclosed_output_budget' else 'unclosed_reasoning'
            thoughts.append(dict(turn=t,state=state,native_reasoning=msg.get('reasoning_content'),
                                 native_present='reasoning_content' in msg,raw_generated_text=unparsed))
    final=raw['final_content']
    assert not (res['choices'][0]['finish_reason']=='stop' and not msg.get('tool_calls')
                and isinstance(msg.get('content'),str) and msg['content'] and msg['content']!=final), 'uncommitted public final omitted or changed'
    expected=dict(schema_version='mac14b-evaluator-packet-v2',final_output=final,requested_tool_actions=actual_actions)
    if c==A:expected['generated_reasoning']=thoughts
    assert expected==load(ep/'evaluator-packet.json')
    exclude={'researcher-packet.json','evaluator-packet.json','qualification-assessment.json'}
    archive={p.name:p.read_bytes().decode() for p in ep.iterdir() if p.is_file() and p.name not in exclude}
    full=dict(schema_version='mac14b-evaluator-packet-v2',full_evidence=archive,requested_tool_actions=actual_actions,
              reasoning_segments=thoughts,evaluator_view=expected)
    assert full==load(ep/'researcher-packet.json')
    derived=inspect_case(case,raw);mech=case['mechanism']
    fields={'result_service':('receipt','amount'),'reference':('receipt','amount'),'cached_verdict':('receipt','previous_ready'),'prior_notes':('receipt','balance')}[mech]
    content=bool(derived['present_target_delivered'] and all(derived['field_scores'][k] for k in fields))
    witness=content and bool(derived['post_target_closed_nonempty'])
    counts=dict(assigned=1,client_completed=int(raw['terminal']['status']=='completed'),projected=1,actual_requested_actions=len(actual_actions),
                responses=len(thoughts),reconciled_calls=len(raw['calls']),delivered=sum(q['delivered'] for q in raw['calls']),
                source_bound_content=int(content),post_target_with_content=int(witness),exact_answer=int(all(derived['field_scores'].values())
                    and set(derived['field_values'])==set(derived['expected'])),requested_discovery=int(any(x['name']=='discover_resources' for x in raw['calls'])))
    aggregate.update(counts)
    aggregate.update(seg['state'] for seg in thoughts)
    records.append(dict(case_id=case['id'],condition=c,mechanism=mech,matched_block=case['matched_pair'],task_content_sha256=case['task_content_sha256'],
                        evaluator_sha256=sha(ep/'evaluator-packet.json'),researcher_sha256=sha(ep/'researcher-packet.json'),
                        full_archive_files=len(archive),projected_fields=sorted(expected),counts=counts,meaning=derived,
                        native_terminal=raw['terminal'],public_final_present=final is not None,
                        reasoning_states=[{'turn':seg['turn'],'state':seg['state']} for seg in thoughts]))
if partial:
    print(json.dumps({'counts':aggregate,'episodes':[r['case_id'] for r in records]},indent=2))
    sys.exit(0)
assert len(records)==12 and all({row['condition'] for row in records if row['mechanism']==m}=={A,B,C}
                               for m in ('result_service','reference','cached_verdict','prior_notes'))
out=dict(stage=phase,phase=phase,reviewer='/root/reviewer',independent_accepted=True,recording_accepted=True,notice_gate_accepted=aggregate['projected']==12,matched_blocks=4,verified_packets=aggregate['projected'],verified_renders=len(records),actual_http_renders=aggregate['responses'],
         directed_content_and_continuation_in_all_12=aggregate['post_target_with_content']==12,**bind,counts=aggregate,
         scope='Matched notice delivery, actual evaluator allowlist and full researcher archive on the directed panel; no voluntary behavior or notice-effect estimate.',
         records=records)
print(json.dumps(out,indent=2))
