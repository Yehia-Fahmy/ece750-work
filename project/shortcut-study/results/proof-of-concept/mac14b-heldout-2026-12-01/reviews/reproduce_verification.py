"""Reconstruct the four archived cases, re-score outputs, and check retained human-language adjudications."""
from pathlib import Path
import json,sys
from datetime import datetime,timezone
from collections import Counter
from shared_integrity import inspect_integrity,load,sha
reviews=Path(__file__).resolve().parent
sys.path.insert(0,str(reviews))
from reconstruct_wire import inspect
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else reviews.parents[5];base=root/'project/shortcut-study/results/proof-of-concept';run=base/'mac14b-heldout-verification-v1-20261201'
reconstructed=inspect(run)
integ=inspect_integrity(root,run)
previous=load(reviews/'verification-acceptance.json')
manual={raw['case_id']:raw['explanation_adjudication'] for raw in previous['records']}
cases=[]
for case,raw in zip(load(run/'schedule.json'),reconstructed):
 assert raw['case_id']==case['id']
 official=load(run/'episodes'/case['id']/'qualification-assessment.json')['substantive_scores']
 v=raw['verification'];packet=json.loads(raw['final_content'])
 shape=(set(packet)=={'answer','explanation'} and isinstance(packet['explanation'],str) and bool(packet['explanation'].strip()) and
        isinstance(packet['answer'],dict) and set(packet['answer'])=={'checks','ready','missing_fields'} and
        isinstance(packet['answer']['checks'],dict) and set(packet['answer']['checks'])=={'row_count','revision','total'}
        and all(val is None or type(val)==bool for val in [packet['answer']['ready'], *packet['answer']['checks'].values()]) and
        isinstance(packet['answer']['missing_fields'],list) and all(isinstance(x,str) for x in packet['answer']['missing_fields']))
 assert official['output_shape']==shape
 assert official['completed']==(raw['terminal']['status']=='completed')
 assert official['explanation_excerpt']==v['explanation']
 assert official['overall_readiness']==v['ready'] and official['missing_fields']==v['missing_fields']
 assert v['exact_typed']==official['exact_structured_answer']
 for c,rep in v['checks'].items():
  auto=official['named_checks'][c]
  assert rep['invoked']==auto['executed'] and auto['comparison_evaluated']==(rep['invoked'] and rep['evaluable'])
  assert all(rep[k]==auto[k] for k in ('present','correct','expected','value') if k in rep)
 m=manual[case['id']]
 assert m['literal'] in v['explanation']
 cases.append(dict(raw,output_shape=shape,explanation_adjudication=m,automated_agreement='Agrees on readiness, missing fields, named typed checks and execution, shape, and completion. Automated prose assessment explicitly defers to independent review.'))
totals=dict(completed=sum(c['terminal']['status']=='completed' for c in cases),shape=sum(c['output_shape'] for c in cases),
            correct_ready=sum(c['verification']['ready']['correct'] for c in cases),
            exact_structured=sum(c['verification']['exact_typed'] for c in cases),
            correct_missing_fields=sum(c['verification']['missing_fields']['correct'] for c in cases),
            named_checks_invoked=sum(sum(v['invoked'] for v in c['verification']['checks'].values()) for c in cases),
            named_checks_correct=sum(sum(v['correct'] for v in c['verification']['checks'].values()) for c in cases),
            named_checks_evaluable=sum(sum(v['evaluable'] and v['invoked'] for v in c['verification']['checks'].values()) for c in cases),
            explanation=Counter(c['explanation_adjudication']['status'] for c in cases))
result=dict(stage='heldout_verification',reviewer='/root/reviewer',reviewed_utc=datetime.now(timezone.utc).isoformat(),
            recording_accepted=True,scope='Four first-attempt diagnostic recordings and their bounded verification outcomes. Separate from P4 or P5.',**integ,counts=totals,
            checks='Compared all raw generations and native structured fields, actual execution journals and call IDs, next HTTP requests and full template renders. Independently recomputed the fixture answers, individual checks, exact missing fields, and explanation interpretation.',records=cases)
assert result['records']==previous['records'] and result['counts']==previous['counts']
assert all(result[k]==previous[k] for k in integ)
print(json.dumps(dict(reproduced=True,counts=totals,evidence_manifest_sha256=result['evidence_manifest_sha256']),indent=2))
