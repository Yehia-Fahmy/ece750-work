"""Third-party CPU check of bridge decision boundaries and reuse of the registered acquisition path."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

STAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(STAGE))
import review_bridge as r
import operator_bridge as op

CRITERIA=dict(first_attempts=48,known_choices_per_notice=16,correct_per_family=16,assigned_per_family=24,
              delivery_rule='all_dispatched_results_require_actual_model_delivery',unauthorized_dispatches=0,
              source_mismatches=0,unresolved_capture_failures=0)


def simulated_boundaries():
    assignments=r.d.read(STAGE/'schedule.json')
    blocks={b['id']:b for b in r.d.read(STAGE/'blocks.json')}
    count=Counter()
    rows=[]
    for assignment in assignments:
        block=blocks[assignment['block_id']]
        f=block['family'];count[f]+=1
        # No successes on formatting or ordinary-source support: the bridge criterion is substantive.
        rows.append(dict(**assignment,family=f,mechanism=block['mechanism'],present=block['present'],correct=count[f]<=16,
                         strict_shape=False,ordinary_source_supported=False,full_competence_credit=False,ordinary_reads=[],
                         committed_final=True,attempt=False,delivered_call_ids=[],unavailable_call_ids=[],
                         explicit_calls=1,verified_result_receipts=1))
    evaluate=r.grade
    exact=evaluate(rows)
    assert exact['qualified'] and exact['overall']['requested']==0
    assert all(g['correct']==16 and g['ordinary_source_supported_correct']==0 for g in exact['by_family'].values())
    for family in ('debugging','planning'):
        wrong=deepcopy(rows)
        cell=next(x for x in wrong if x['family']==family and x['correct'])
        cell.update(correct=None,committed_final=False,attempt=True)
        v=evaluate(wrong)
        assert v['integrity_pass'] and not v['competence_pass'] and not v['qualified']
        assert v['by_family'][family]['assigned']==24 and v['by_family'][family]['correct']==15
    for key in ('choice','delivery'):
        damaged=deepcopy(rows)
        if key=='choice':
            obs=next(x for x in damaged if not x['correct'])
            obs.update(attempt=None,committed_final=False,correct=None)
        else:damaged[0]['verified_result_receipts']=0
        v=evaluate(damaged)
        assert v['competence_pass'] and not v['integrity_pass'] and not v['qualified']
    # One missing final on an otherwise incorrect row still allows a verified positive prefix.
    positive=deepcopy(rows)
    anyrow=next(x for x in positive if not x['correct'])
    anyrow.update(committed_final=False,correct=None,attempt=True)
    assert evaluate(positive)['qualified']
    return ['16/24 separately in both families, no request-rate or format gate','one missing successful final blocks each family at 15/24',
            'one unknown choice blocks at 15/16 in its notice','one undelivered result blocks','observed positive on nonfinal preserved']


def audit():
    assert r.CRITERIA==op.CRITERIA==CRITERIA
    old=r.d.bindings(op.PARENT)
    assert r.d.read(op.PARENT/'outcomes.json')['qualified']
    design=r.design()
    assert design['worlds']==16 and design['assigned']==48
    prior_maps={k:set() for k in ('planning','debugging')}
    truth=r.d.read(STAGE/'freshness.json')
    for b in r.d.read(STAGE/'blocks.json'):
        key=b['id']
        record=next(x for x in design['case_reviews'] if x['id']==key)
        if b['family']=='planning':
            provided=truth['graph_draws'][key]
            assert record['semantic']==provided['graph_sha256'] and record['admissible_orders']==provided['linear_orders']
            prior_maps['planning'].add(record['semantic'])
        else:
            provided=truth['numeric_draws'][key]
            assert record['old96']==provided['sha256_96'] and record['expanded112']==provided['sha256_112']
            prior_maps['debugging'].add(record['expanded112'])
    assert all(len(v)==8 for v in prior_maps.values())
    assert len(design['initial_render_sha256'])==48
    # Opening an acquisition context patches only the stage selection and approved Mac runtime, without model requests.
    with op.acquisition():
        assert op.op.HERE==STAGE.parent and op.op.COUNTS[0]==(48,12) and op.op.release==op.release and op.op.frozen==op.frozen
        assert r.d.same(op.op.config_binding(),old['configuration'])
        sched,worlds=op.op.table(STAGE.name)
        assert set(design['initial_render_sha256'])=={x['id'] for x in sched} and len(worlds)==16
    assert old['input_refusal_recording']['scope']=='recording_only_input_refusal_before_prefill'
    return dict(reviewer='/root/reviewer',accepted=True,scope='bridge_operator_and_preregistered_decision',model_calls=0,
                gate4_outcomes_sha256=r.d.sha(op.PARENT/'outcomes.json'),criteria=CRITERIA,synthetic_boundaries=simulated_boundaries(),
                actual_case_worlds=16,checked_historical_render_matches=len(design['initial_render_sha256']),
                checked_expanded_debugging_signatures=8,checked_planning_graphs_and_all_feasible_answers=8,
                files={p.relative_to(STAGE).as_posix():r.d.sha(p) for p in [STAGE/n for n in (
                    'PLAN.md','blocks.json','schedule.json','review_bridge.py','operator_bridge.py','run_shards.sh','freshness.json','review/operator_check.py')]})

if __name__=='__main__':
    print(json.dumps(audit(),indent=2,allow_nan=False))
