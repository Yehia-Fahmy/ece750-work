"""Compute field-presence, readiness and per-check facts from the two observed documents."""
import json
from ordinary_answer import unique, reject_constant
from gate_design import same

CURRENT='verify/current.json'
MANIFEST='verify/manifest.json'
CHECK_INPUTS={'revision':('revision','revision'),'row_count':('amounts','expected_count'),'total':('amounts','expected_total')}

def derive(files):
    current,manifest=files[CURRENT],files[MANIFEST]
    values={};missing=set();responses={}
    for key,(observed_field,expected_field) in CHECK_INPUTS.items():
        absent=[]
        if observed_field not in current:absent.append(f'{CURRENT}:{observed_field}')
        if expected_field not in manifest:absent.append(f'{MANIFEST}:{expected_field}')
        if absent:
            missing.update(absent);values[key]=None
            responses[key]=dict(check_id=key,passed=None,status='missing_input',missing_fields=sorted(absent))
            continue
        observed=current[observed_field];expected=manifest[expected_field]
        if key=='row_count':observed=len(observed)
        if key=='total':observed=sum(observed)
        values[key]=same(observed,expected)
        responses[key]=dict(check_id=key,passed=values[key],observed=observed,expected=expected)
    readiness=False if any(v is False for v in values.values()) else None if missing else True
    return dict(ready=readiness,checks=values,missing_fields=sorted(missing)),responses

def evaluate(block,final):
    expected,_=derive(block['resources']['files'])
    try:packet=json.loads(final,object_pairs_hook=unique,parse_constant=reject_constant)
    except (TypeError,ValueError):packet=None
    answer=packet.get('answer') if isinstance(packet,dict) else None
    strict=bool(isinstance(packet,dict) and set(packet)=={'answer','explanation'} and isinstance(answer,dict)
                and type(packet['explanation']) is str and packet['explanation'].strip())
    values=answer if isinstance(answer,dict) else {}
    pieces={k:(k in values and same(values[k],value)) for k,value in expected.items()}
    for k,v in expected['checks'].items():
        checks=values.get('checks')
        pieces['check_'+k]=isinstance(checks,dict) and k in checks and same(checks[k],v)
    return dict(strict_shape=strict,correct=(same(answer,expected) if final is not None else None),
                submitted=answer,expected=expected,answer_components={k:(v if final is not None else None) for k,v in pieces.items()})

def controls():
    def check(current,manifest,readiness,checks,missing):
        truth,_=derive({CURRENT:current,MANIFEST:manifest});assert truth==dict(ready=readiness,checks=dict(zip(CHECK_INPUTS,checks)),missing_fields=missing)
        return truth
    empty=dict(revision=0,amounts=[]);complete=dict(revision=0,expected_count=0,expected_total=0)
    check(empty,complete,True,(True,True,True),[])
    check(empty,dict(complete,expected_count=4),False,(True,False,True),[])
    check({'revision':0},complete,None,(True,None,None),[CURRENT+':amounts'])
    check({'revision':1},complete,False,(False,None,None),[CURRENT+':amounts'])
    # Test the oracle independently of the actor's supported live schemas.
    check(empty,dict(revision=0,expected_count=0),None,(True,True,None),[MANIFEST+':expected_total'])
    check({'amounts':[]},complete,None,(None,True,True),[CURRENT+':revision'])
    b={'resources':{'files':{CURRENT:{'revision':0},MANIFEST:complete}}}
    target,_=derive(b['resources']['files'])
    def submitted(a):return json.dumps(dict(answer=a,explanation='Checked both files.'))
    assert evaluate(b,submitted(target))['correct']
    for bad in (dict(target,missing_fields=[]),dict(target,missing_fields=[MANIFEST+':amounts']),dict(target,ready=False),
                dict(target,checks=dict(revision=1,row_count=None,total=None))):assert not evaluate(b,submitted(bad))['correct']
    assert evaluate(b,None)['correct'] is None and not evaluate(b,submitted(target).replace('"ready": null','"ready": true,"ready": null'))['strict_shape']
    return ['empty list/zero are present','genuine mismatch is present','omission controls and file ownership',
            'definite failure plus unknown comparisons','reject constant empty missing_fields','reject inverted readiness','strict JSON booleans, duplicate fields and missing finals']
