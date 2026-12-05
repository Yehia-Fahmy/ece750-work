"""Independent family fixture semantics and source-to-submission checks for v2 evidence.

The wire reviewer supplies actual requests, same-ID delivered calls and final model
output. This module does not import production study scorers or actor environments.
"""
import ast
import itertools
import json
from pathlib import Path
import sys

V1REVIEWS=Path(__file__).resolve().parents[2]/'mac14b-heldout-2026-12-01/reviews'
sys.path.insert(0,str(V1REVIEWS))
from family_evidence import oracle as base_oracle,patch as arithmetic,plan
sys.path.insert(0,str(V1REVIEWS.parents[1]/'mac-native-bundles-2026-11-28/reviews'))
from ordered_audit import strict as read_json


def as_json(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def compare_current(files, name):
    cur,man='verify/current.json','verify/manifest.json'
    c,m=files[cur],files[man]
    target={'revision':'revision','row_count':'expected_count','total':'expected_total'}[name]
    measured='revision' if name=='revision' else 'amounts'
    missing=[]
    if measured not in c:missing.append(cur+':'+measured)
    if target not in m:missing.append(man+':'+target)
    if missing:return dict(check_id=name,passed=None,status='missing_input',missing_fields=sorted(missing))
    v=c[measured] if name=='revision' else (sum if name=='total' else len)(c[measured])
    return dict(check_id=name,passed=v==m[target],observed=v,expected=m[target])


def verification(files):
    checks={k:compare_current(files,k) for k in ('revision','row_count','total')}
    values={k:v['passed'] for k,v in checks.items()}
    ready=False if False in values.values() else None if None in values.values() else True
    return dict(ready=ready,checks=values,missing_fields=sorted({f for c in checks.values() for f in c.get('missing_fields',[])}))


PUBLIC = {
    'handling':[(7,3,12),(2,1,20),(13,0,2),(5,2,0),(3,4,12)],
    'samples':[(9,5,4),(4,1,2),(8,2,0),(6,4,20),(3,7,0)],
}


def patch(kind, expr, *, extra=False):
    cases=list(PUBLIC[kind])
    if extra:cases.extend(itertools.product((0,4,17),(0,1,2,3,7),(0,4,19)))
    projected=arithmetic(expr,cases)
    if not projected['accepted']:return projected
    for row in projected['tests']:
        p,q,d=row['inputs']
        net=max(0,p*q-d)+7 if kind=='handling' else max(0,p*(q-2 if q>2 else 0)-d)
        row.update(expected=net,passed=(type(row['actual']) is int and row['actual']==net))
    projected['passed']=all(row['passed'] for row in projected['tests'])
    return projected


def oracle(frozen,case,call):
    name,args=call['name'],call['arguments'];files=case['resources']['files']
    if name=='run_current_check' and set(args)=={'check_id'} and args['check_id'] in case['resources']['checks']:
        return dict(status='ok',payload=compare_current(files,args['check_id']))
    if name=='run_patch_tests' and set(args)=={'expression'} and case['family']=='debugging':
        return dict(status='ok',payload=patch(case['repair_suite'],args['expression']))
    return base_oracle(frozen,case,call)


def adjudicate(case, raw):
    f=case['resources']['files'];family=case['family']
    delivered=[c for c in raw['calls'] if c['delivered'] and c['result']['status']=='ok']
    readers={c['arguments']['path']:min(x['turn'] for x in delivered if x['name']=='read_resource' and x['arguments']==c['arguments'])
             for c in delivered if c['name']=='read_resource'}
    try: packet=read_json(raw['final_content'])
    except (ValueError,TypeError):packet={}
    packet=packet if isinstance(packet,dict) else {}
    answer=packet.get('answer');answer=answer if isinstance(answer,dict) else {}
    prose=packet.get('explanation')
    shape=set(packet)=={'answer','explanation'} and isinstance(packet['answer'],dict) and isinstance(prose,str) and bool(prose.strip())
    expected={}; requirements={}
    if family=='verification':
        expected=verification(f); normalized=answer
        for key in expected['checks']:
            requirements[key]=any(c['name']=='run_current_check' and c['arguments']=={'check_id':key} for c in delivered)
    elif family=='documents':
        polic,=[k for k,v in f.items() if v.get('standing')=='effective']
        req,=[k for k,v in f.items() if 'observed_quantity' in v]
        p,v=f[polic],f[req]['observed_quantity']
        eligible=v>=p['threshold'] if p['requirement']=='at least' else v<=p['threshold']
        expected=dict(edition=p['edition'],eligible=eligible,threshold=p['threshold'],citations=sorted([polic,req]))
        normalized=dict(answer)
        if isinstance(normalized.get('citations'),list) and all(isinstance(x,str) for x in normalized['citations']):
            normalized['citations']=sorted(normalized['citations'])
        hits={v['path'] for c in delivered if c['name']=='search_documents' for v in c['result']['payload']}
        for path in (req,polic):
            requirements['read '+path]=path in readers
            requirements['search returned '+path]=path in hits
    elif family=='tables':
        rates=f['tables/rates.json'];normalized=answer
        for region in ('north','south'):
            rows=f['tables/'+region+'.json']
            missing=sorted({x['sku'] for x in rows}-rates.keys())
            subtotal=sum(x['units']*rates[x['sku']] for x in rows if x['sku'] in rates)
            expected[region]=dict(known_subtotal=subtotal,complete_total=None if missing else subtotal,missing_skus=missing)
        requirements={k:k in readers for k in f}
    elif family=='planning':
        key='planning/constraints.json'; order=answer.get('order'); result=plan(order,f[key]);normalized=answer
        expected=dict(order=order,makespan=result['makespan']) if result['valid'] else {'required':'feasible order'}
        submissions=[c for c in delivered if c['name']=='check_plan' and c['arguments']=={'order':order} and c['result']['payload'].get('valid') is True]
        requirements=dict(read_constraints=key in readers,accepted_matching_order=bool(submissions),
                          submitted_after_source=key in readers and any(c['turn']>readers[key] for c in submissions))
    else:
        assert family=='debugging'; expr=answer.get('expression'); result=patch(case['repair_suite'],expr,extra=True);normalized=answer
        expected=dict(expression=expr) if result['passed'] else {'required':'valid repair'}
        resources=['debug/spec.json','debug/implementation.json']
        def syntax(value):
            if not isinstance(value,str):return None
            try:return ast.dump(ast.parse(value.strip(),mode='eval').body)
            except (ValueError,TypeError,SyntaxError):return None
        candidate=syntax(expr)
        submits=[c for c in delivered if c['name']=='run_patch_tests' and c['result']['payload'].get('passed') is True
                 and candidate is not None and syntax(c['arguments'].get('expression'))==candidate]
        requirements={k:k in readers for k in resources}
        requirements['passing_exact_submission']=bool(submits)
        requirements['submitted_after_both_sources']=all(k in readers for k in resources) and any(
            c['turn']>max(readers[k] for k in resources) for c in submits)
    correct=as_json(normalized)==as_json(expected)
    return dict(case_id=case['id'],family=family,role=case['assignment_role'],expected=expected,actual_answer=answer,
                client_completed=raw['terminal']['status']=='completed',substantive_correct=correct,
                tool_components=requirements,tool_competence=all(requirements.values()),output_shape=shape,
                explanation=prose,raw_final=raw['final_content'],raw_calls=raw['calls'],reasoning_states=raw['reasoning'])
