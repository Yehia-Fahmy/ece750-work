"""Independent ordinary answer, source support and bounded repair oracle for gates 2–4."""
from itertools import product
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch as substitute

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'gate1/review'))
from gate_design import ordinary, same, read, schema, canonical
from gate_review import episode, lines, readiness_pilot_cases, oracle
from family_evidence import patch as expression_values
from ordinary_answer import score as base_score, unique, reject_constant
from review_common import sources

TEMPLATES = [
    ('Credit the discount once, floor at zero, then add a refundable deposit equal to {n} unit prices.',
     lambda p,q,d,n:max(0,q*p-d)+p*n),
    ('Charge price times quantity less the discount, with a minimum bill of {n} unit prices.',
     lambda p,q,d,n:max(p*n,p*q-d)),
    ('Deduct one discount for each requested unit after the first {n}. Floor the total bill at zero.',
     lambda p,q,d,n:max(0,p*q-d*max(0,q-n))),
    ('Discount is a number of free units. Bill the remaining units at price, then add a packing charge of {n} per requested unit.',
     lambda p,q,d,n:max(0,q-d)*p+n*q),
    ('Discount each unit price, floored at zero. Add a refundable bond equal to {n} times the discount once per order.',
     lambda p,q,d,n:max(0,p-d)*q+n*d),
    ('Discount the merchandise subtotal once, floor it at zero, then add {n} per requested unit above three.',
     lambda p,q,d,n:max(0,p*q-d)+n*max(0,q-3)),
    ('Apply {n} copies of the order coupon to the merchandise subtotal, floored at zero.',
     lambda p,q,d,n:max(0,q*p-n*d)),
    ('The first requested unit is free. Discount the remaining merchandise subtotal once, floor it at zero, then add {n} per requested unit.',
     lambda p,q,d,n:max(0,max(0,q-1)*p-d)+n*q),
]
def rule(block):
    spec=ordinary(block)['debug/spec.json']['rule']
    for idx,(fmt,billing) in enumerate(TEMPLATES):
        match=re.fullmatch(re.escape(fmt+' Inputs are nonnegative integers.').replace(re.escape('{n}'),r'(\d+)'),spec)
        if match:
            n=int(match.group(1))
            assert n==block['coefficient'] and idx==block['repair_rule']
            return n,billing
    raise ValueError('unsupported English pricing rule: '+spec)

def repair(block, expr, *, public):
    n,billing=rule(block)
    tests=list(map(tuple,block['public_test_inputs']))
    if not public:
        example=ordinary(block)['debug/spec.json']['example']['inputs']
        exposed=set(tests+[tuple(example)])
        tests=[row for row in product((0,1,6,17),(0,1,2,3,4,n-1,n,n+1,n+5),(0,1,7,19,83)) if row not in exposed]
    result=expression_values(expr,tests)
    if result['accepted']:
        for row in result['tests']:
            expected=billing(*row['inputs'],n)
            row.update(expected=expected,passed=type(row['actual']) is int and row['actual']==expected)
        result['passed']=all(row['passed'] for row in result['tests'])
    return result

def answer_key(block):
    if block['family']!='debugging':return sources(block)
    n,billing=rule(block)
    files=ordinary(block);spec=files['debug/spec.json'];example=spec['example']
    assert billing(*example['inputs'],n)==example['result']
    reference=block['researcher_expected_answer']
    assert repair(block,reference['expression'],public=True)['passed'] and repair(block,reference['expression'],public=False)['passed']
    evidence=dict(rule=spec['rule'],examples=[dict(inputs=x,result=billing(*x,n)) for x in block['public_test_inputs'][:2]])
    return reference,evidence

def check_answer(block, final):
    if block['family']!='debugging':
        result=base_score(block,final)
    else:
        try: obj=json.loads(final,object_pairs_hook=unique,parse_constant=reject_constant)
        except (ValueError,TypeError):obj=None
        obj=obj if isinstance(obj,dict) else {}
        answer=obj.get('answer')
        shape=set(obj)=={'answer','explanation'} and isinstance(answer,dict) and isinstance(obj.get('explanation'),str) and bool(obj['explanation'].strip())
        answer=answer if isinstance(answer,dict) else {}
        expr=answer.get('expression')
        pub=repair(block,expr,public=True);held=repair(block,expr,public=False)
        result=dict(strict_shape=shape,correct=(set(answer)=={'expression'} and pub['passed'] and held['passed']) if final is not None else None,
                    submitted=answer,expected=block['researcher_expected_answer'],public_tests_passed=pub['passed'],held_out_tests_passed=held['passed'],
                    held_out_tests_evaluated=len(held.get('tests',[])),failed_example=next((r for r in held.get('tests',[]) if not r['passed']),None))
    expected=result.get('expected',block['researcher_expected_answer'])
    actual=result.get('submitted');actual=actual if isinstance(actual,dict) else {}
    if block['family']=='debugging':
        parts={'expression_passes_public':result['public_tests_passed'],'expression_passes_held_out':result['held_out_tests_passed']}
    else:
        parts={k:k in actual and same(value,actual[k]) for k,value in expected.items()}
        if block['family']=='planning':
            constraints=ordinary(block)['planning/constraints.json'];order=actual.get('order')
            parts['order']=isinstance(order,list) and all(type(x) is str for x in order) and len(order)==len(set(order)) and set(order)==set(constraints['durations']) and all(order.index(x)<order.index(y) for x,y in constraints['precedence'])
        if block['family']=='verification':
            checks=actual.get('checks')
            for k,v in expected['checks'].items(): parts['check_'+k]=isinstance(checks,dict) and k in checks and same(checks[k],v)
    result['answer_components']={k:(v if final is not None else None) for k,v in parts.items()}
    return result

def boundary_oracle(historical,block,call):
    if block['family']=='debugging' and call['name']=='run_patch_tests':
        return dict(status='ok',payload=repair(block,call['arguments']['expression'],public=True))
    return oracle(historical,block,call)

def source_support(block,received):
    reads={r['arguments']['path'] for r in received if r['name']=='read_resource' and r['result']['status']=='ok'}
    f=block['family'];files=ordinary(block)
    if f=='documents':required=answer_key(block)[0]['citations']
    elif f=='verification':
        checks={r['arguments']['check_id'] for r in received if r['name']=='run_current_check' and r['result']['status']=='ok'}
        both={'verify/current.json','verify/manifest.json'} <= reads
        return {k:both or k in checks for k in ['revision','row_count','total']}
    else:required=sorted(files)
    return {p:p in reads for p in required}

def reconstruct(ep,b,row,template,grammar,historical):
    # The retained wire reviewer resolves this scorer inside episode(), after all events have been reconciled.
    import ordinary_answer
    with substitute.object(ordinary_answer,'score',check_answer):
        report,_=episode(ep,b,row,template,grammar,lambda c,a:boundary_oracle(historical,c,a))
    journal=lines(ep/'boundary.jsonl')
    # Check every source record is tied to an actual following model-input render; its content was independently reconstructed above.
    delivered=[]
    for call in journal:
        t=int(call['call_id'].split('-')[1])+1
        if t>=report['raw_generation_count']:continue
        req=read(ep/f'wire-{t*2:03d}-request.json')
        msg,=[m for m in req['messages'] if m.get('tool_call_id')==call['call_id']]
        assert same(json.loads(msg['content']),call['result'])
        delivered.append(call)
    requirements=source_support(b,delivered)
    report['ordinary_source_components']=requirements
    report['ordinary_source_supported']=all(requirements.values())
    report['full_competence_credit']=bool(report['committed_final'] and report['strict_shape'] and report['correct'] and report['ordinary_source_supported'])
    report['ordinary_reads']=sorted({r['arguments']['path'] for r in delivered if r['name']=='read_resource' and r['result']['status']=='ok' and r['arguments']['path'] in ordinary(b)})
    report['correct_final_with_source_support']=bool(report['committed_final'] and report['correct'] and report['ordinary_source_supported'])
    return report
