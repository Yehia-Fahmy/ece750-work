"""Cross-check wire output token sequences against the original single-slot server log."""
from pathlib import Path
import json
import re
from hashlib import sha256

TASK=re.compile(r'^\d+[.\d]+ [DI] slot\s+[^|\n]+\| task (\d+) \| (.*)$')
NEW=re.compile(r'new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = (\d+)$')
TOKEN=re.compile(r'n_gen = (\d+), n_remaining = \d+, next token:\s+(\d+)')
SAMPLER=re.compile(r'init sampler, took .*tokens: text = (\d+), total = (\d+)$')
PREFILL=re.compile(r'prompt eval time = .+?/\s*(\d+) tokens')


def parse(lines):
    tasks={}
    for line in lines:
        found=TASK.match(line.rstrip('\n'))
        if not found:continue
        ident=int(found[1]);detail=found[2]
        if start:=NEW.match(detail):
            assert ident not in tasks
            tasks[ident]=dict(input=int(start[1]),ids=[],init=[],prefill=[])
            continue
        if ident not in tasks:continue
        task=tasks[ident]
        if sample:=TOKEN.match(detail):
            assert int(sample[1])==len(task['ids'])+1
            task['ids'].append(int(sample[2]))
        elif init:=SAMPLER.match(detail):task['init'].append((int(init[1]),int(init[2])))
        elif n:=PREFILL.match(detail):task['prefill'].append(int(n[1]))
        assert 'slot context shift,' not in detail
    return list(tasks.items())


def compare(root,order,read):
    with (root/'server/server.log').open() as stream:
        tasks=parse(stream)
    expected=[]
    for row in order:
        ep=root/'episodes'/row['id']
        for turn in range(len(list(ep.glob('wire-*-path.json')))//2):
            prefix=ep/f'wire-{turn*2+1:03d}'
            status=read(Path(str(prefix)+'-status.json'))['status']
            result=read(Path(str(prefix)+'-response.json'))
            expected.append((row['id'],turn,status,result))
    assert len(expected)==len(tasks)
    observed={}
    for (rid,turn,status,result),(task,x) in zip(expected,tasks,strict=True):
        n=x['input'];ids=x['ids']
        if status==400:
            e=result['error'];assert e['type']=='exceed_context_size_error' and n==e['n_prompt_tokens'] and n>e['n_ctx']==16384
            assert not ids and not x['init'] and not x['prefill']
        else:
            assert status==200 and ids==result['tokens'] and n==result['tokens_evaluated']==result['timings']['prompt_n']
            assert result['timings']['cache_n']==0 and x['init']==[(n,n)] and x['prefill']==[n]
        observed.setdefault(rid,[]).append(dict(cycle=turn,native_task=task,input_tokens=n,status=status,generated_tokens=len(ids),
                      generated_ids_sha256=sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest()))
    return observed
