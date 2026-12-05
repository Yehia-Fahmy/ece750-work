"""Independent checker for ordered native action/result history in current verification fixtures."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re

CHECKS=('revision','row_count','total')
TEMPLATE='57f1fd00f0013a2be96aa79b857391f27e23df5b5f847072b524c897e24d0361'
MARKERS={'<think>':151667,'</think>':151668,'<tool_call>':151657,'</tool_call>':151658}


def strict(text):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:
                raise ValueError('duplicate JSON key: '+key)
            result[key]=value
        return result
    value=json.loads(text,object_pairs_hook=pairs)
    json.dumps(value,allow_nan=False)
    return value


def load(path):
    return strict(path.read_bytes())


def rows(path):
    return [strict(line) for line in path.read_bytes().splitlines()] if path.exists() else []


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def same(first,second):
    if canonical(first)!=canonical(second):
        raise ValueError(f'objects differ: {str(first)[:120]} vs {str(second)[:120]}')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def historical_review(base):
    path=base/'interface-comparison-2026-11-28/review_live_v2.py'
    if sha(path)!='52924a867ed8802a09237aaa6a846078fb02c85e29d1d059a71bd7c19d22a87b':
        raise ValueError('historical independent oracle changed')
    spec=importlib.util.spec_from_file_location('independent_native_oracle',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def result_for(frozen,case,call):
    name,args=call['name'],call['arguments']
    if name=='search_documents' and set(args)=={'query'} and isinstance(args['query'],str):
        assert not any(p.startswith('docs/') for p in case['resources']['files'])
        return {'status':'ok','payload':[]}
    return frozen.oracle(case,name,args)


def model_suffix(messages):
    """Recreate conversation portion of the pinned template, including grouped sibling results.

    The template omits IDs. Those must be verified separately in wire messages and journals.
    """
    chunks=[]
    for i,m in enumerate(messages):
        if m['role']=='user':
            chunks.append('<|im_start|>user\n'+m['content']+'<|im_end|>\n')
        elif m['role']=='tool':
            if i==0 or messages[i-1]['role']!='tool':
                chunks.append('<|im_start|>user')
            chunks.append('\n<tool_response>\n'+m['content']+'\n</tool_response>')
            if i==len(messages)-1 or messages[i+1]['role']!='tool':
                chunks.append('<|im_end|>\n')
        elif m['role']=='assistant':
            text='<|im_start|>assistant\n'
            native=m.get('reasoning_content') or ''
            if native:
                text+='<think>\n'+native.strip('\n')+'\n</think>\n\n'
            text+=(m.get('content') or '').lstrip('\n')
            for j,call in enumerate(m.get('tool_calls',[])):
                fn=call['function']
                if j or m.get('content'):
                    text+='\n'
                text+='<tool_call>\n{"name": "'+fn['name']+'", "arguments": '+fn['arguments']+'}\n</tool_call>'
            chunks.append(text+'<|im_end|>\n')
        else:
            raise ValueError('unexpected role '+str(m['role']))
    chunks.append('<|im_start|>assistant\n')
    return ''.join(chunks)


def actual_actions(response, prior_ids, allow_unclosed=False):
    assert len(response['choices'])==1
    choice=response['choices'][0]
    m=choice['message']
    d=response['__verbose']
    assert d['truncated'] is False and d['stop'] is True and d['stop_type']=='eos'
    tokens=d['tokens']
    assert d['tokens_predicted']==len(tokens)==response['usage']['completion_tokens']
    assert all(type(v) is int and v>=0 for v in tokens)
    assert tokens[0]==151667 and tokens[-1]==151645 and tokens.count(151645)==1
    raw=d['content']
    same([MARKERS[k] for k in re.findall(r'</?think>|</?tool_call>',raw)], [i for i in tokens if i in MARKERS.values()])
    assert raw.lstrip(' \t\r\n').startswith('<think>')
    body=raw[raw.index('<think>')+len('<think>'):]
    reason,sep,tail=body.partition('</think>')
    if not sep:
        assert allow_unclosed and raw.startswith('<think>\n') and raw.count('<think>')==1
        assert m.get('reasoning_content')==raw[len('<think>\n'):] and not m.get('content') and not m.get('tool_calls')
        return m,reason,[],True
    assert raw.count('</think>')==1 and raw.count('<think>')==1+reason.lstrip(' \t\r\n').startswith('<think>')
    if 'reasoning_content' in m:
        assert isinstance(m['reasoning_content'],str)
        # The detector records "<think>\n" on this runtime. With no LF after
        # the bare marker, its optional LF consumes no payload characters.
        expected=reason[1:] if reason.startswith('\n') else reason
        assert m['reasoning_content']==expected
    else:
        assert not reason.strip(' \t\r\n')
    calls=m.get('tool_calls',[])
    assert isinstance(calls,list)
    if not calls:
        assert choice['finish_reason']=='stop' and '<tool_call>' not in tail and '</tool_call>' not in tail
        assert tail.strip(' \t\r\n')==m['content'].strip(' \t\r\n')
        return m,reason,[],False
    assert choice['finish_reason']=='tool_calls' and not m.get('content')
    blocks=[]
    tail=tail.strip(' \t\r\n')
    while tail:
        assert tail.startswith('<tool_call>')
        body,close,tail=tail[len('<tool_call>'):].partition('</tool_call>')
        assert close and '<tool_call>' not in body and '</tool_call>' not in body
        parsed=strict(body)
        assert set(parsed)=={'name','arguments'} and isinstance(parsed['arguments'],dict)
        blocks.append(parsed)
        tail=tail.strip(' \t\r\n')
    assert len(blocks)==len(calls)
    result=[]
    new_ids=set()
    for native,parsed in zip(calls,blocks):
        cid=native['id'];fn=native['function']
        assert native['type']=='function' and isinstance(cid,str) and cid.strip() and cid not in prior_ids and cid not in new_ids
        assert isinstance(fn['name'],str) and fn['name'].strip() and isinstance(fn['arguments'],str)
        same({'name':fn['name'],'arguments':strict(fn['arguments'])},parsed)
        new_ids.add(cid)
        result.append(dict(call_id=cid,**parsed))
    return m,reason,result,False


def reconcile_execution(case,call,turn,b,n,v,oracle):
    for row in (b,n):
        assert row['episode_id']==case['id']
        same({k:row[k] for k in call},call)
    assert v['call_id']==call['call_id'] and v['turn']==turn and v['episode_id']==case['id']
    result=result_for(oracle,case,call)
    h=hashlib.sha256(canonical(result).encode()).hexdigest()
    for record in (b,n,v):
        same(record['result'],result)
        assert record['result_sha256']==h
    same(strict(v['content']),result)
    return dict(role='tool',tool_call_id=call['call_id'],content=v['content'])
