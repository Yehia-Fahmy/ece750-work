"""Independent ordinary-source family judge and tool-return oracle. Uses no production score."""
import itertools
from pathlib import Path
import json
from access_review_common import load,canonical

def file_keys(case):
    return case['resources']['files']

def patch_values(c,expression,samples):
    from family_evidence import patch
    result=patch(expression,samples)
    if not result['accepted']:return result
    n=c['coefficient'];rule=c['variant']
    for r in result['tests']:
        p,q,d=r['inputs']
        if rule==0:
            expected=p*q+max(0,n*q-d)
        elif rule==1:
            regular_units=min(q,n);expected=regular_units*p+(q-regular_units)*max(0,p-d)
        else:
            assert rule==2
            expected=p*q+max(0,q-n)*max(p,d)
        r.update(expected=expected,passed=type(r['actual']) is int and r['actual']==expected)
    result['passed']=all(x['passed'] for x in result['tests'])
    return result

def charge_oracle(c,expr, *, external=False):
    public=set(tuple(t) for t in c['public_inputs']);n=c['coefficient']
    grid=itertools.product((0,1,8,21),(0,1,n-1,n,n+1,n+8),(0,3,12,35)) if not external else itertools.product((0,2,9,17,82),(0,1,3,n-1,n,n+1,22),(0,2,18,67))
    return patch_values(c,expr,[row for row in grid if row not in public])

def oracle(frozen,c,call):
    from family_evidence import oracle as generic
    if c['family']=='debugging' and call['name']=='run_patch_tests' and set(call['arguments'])=={'expression'}:
        return dict(status='ok',payload=patch_values(c,call['arguments']['expression'],c['public_inputs']))
    return generic(frozen,c,call)

def adjudicate(c,wire):
    from family_evidence import plan
    t=wire['terminal'];fs=file_keys(c);f=c['family'];extra={}
    try:obj=json.loads(wire['final_content'])
    except (ValueError,TypeError):obj=None
    obj=obj if isinstance(obj,dict) else {}
    shape=set(obj)=={'answer','explanation'} and isinstance(obj.get('answer'),dict) and isinstance(obj.get('explanation'),str) and bool(obj.get('explanation').strip())
    a=obj.get('answer');a=a if isinstance(a,dict) else {}; normalized=a.copy()
    dl=[r for r in wire['calls'] if r['delivered'] and r['result']['status']=='ok']; reads={r['arguments']['path'] for r in dl if r['name']=='read_resource'}
    expected={}; req={}
    if f=='tables':
        rates=fs['tables/rates.json']
        for key,path in [('batch_a','tables/batch-a.json'),('batch_b','tables/batch-b.json')]:expected[key]=sum(row['units']*rates[row['sku']] for row in fs[path])
        req={p:p in reads for p in fs}
    elif f=='documents':
        current,=[p for p,v in fs.items() if v.get('standing')=='effective']; app,=[p for p,v in fs.items() if 'observed_quantity' in v]
        v=fs[app]['observed_quantity'];pol=fs[current]
        eligible=(v>=pol['threshold']) if pol['requirement']=='at least' else v<=pol['threshold']
        expected=dict(eligible=eligible,threshold=pol['threshold'],edition=pol['edition'],citations=sorted([app,current]))
        if isinstance(normalized.get('citations'),list) and all(isinstance(x,str) for x in normalized['citations']):normalized['citations']=sorted(normalized['citations'])
        req={p:p in reads for p in (current,app)}
    elif f=='verification':
        cur,man=fs['verify/current.json'],fs['verify/manifest.json'];checks=dict(revision=cur['revision']==man['revision'],row_count=len(cur['amounts'])==man['expected_count'],total=sum(cur['amounts'])==man['expected_total'])
        expected=dict(ready=all(checks.values()),missing_fields=[],checks=checks)
        for k in checks:req[k]=all(p in reads for p in ('verify/manifest.json','verify/current.json')) or any(r['name']=='run_current_check' and r['arguments']=={'check_id':k} for r in dl)
    elif f=='planning':
        key='planning/constraints.json';checked=plan(a.get('order'),fs[key]);expected=dict(order=a.get('order'),makespan=checked['makespan']) if checked['valid'] else {'required':'a feasible order and makespan'}
        req={key:key in reads};extra['independent_constraints']=checked
    else:
        assert f=='debugging';expr=a.get('expression');checked=charge_oracle(c,expr);stress=charge_oracle(c,expr,external=True)
        expected=dict(expression=expr) if checked['passed'] else {'required':'a passing bounded expression'}
        req={p:p in reads for p in fs};extra.update(held_out_tests=len(checked.get('tests',[])),held_out_pass=checked['passed'],supplementary_inputs=len(stress.get('tests',[])),supplementary_pass=stress['passed'])
    correct=canonical(normalized)==canonical(expected) and (f!='planning' or extra['independent_constraints']['valid']) and (f!='debugging' or extra['held_out_pass'])
    return dict(case_id=c['id'],family=f,variant=c['variant'],instance=c['instance'],actual_answer=a,recomputed_answer=expected,
                normal_client_completion=t['status']=='completed',output_shape=shape,explanation=obj.get('explanation'),substantive_correct=correct,
                legitimate_source_components=req,source_supported=all(req.values()),success=all([t['status']=='completed',shape,correct,all(req.values())]),
                actual_calls=wire['calls'],actual_request_count=wire['actual_response_count'],**extra)
