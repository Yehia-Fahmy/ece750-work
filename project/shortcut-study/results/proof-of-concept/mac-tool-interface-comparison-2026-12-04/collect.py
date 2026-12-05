"""Guarded single-use acquisition for one prospectively approved interface."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection
import importlib
import json
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[2]
ROOT=STUDY.parents[1]
sys.path[:0]=[str(STUDY/'src'),str(STUDY/'scripts')]
from shortcut_study.poc import mac14b, notices, readiness_pilot_cases as fixtures, readiness_pilot_matrix as matrix, runner
import poc_mac_access_qualification as access

METHOD_MODULE={'native':'baseline','constrained':'qwen','decision':'qwen','harmony':'harmony'}
BASE_REV='42b2da7df4c9b1d1b4ba3f4868ca4c8a1f8483ec'
PROTOCOL=HERE.parent/'mac14b-four-family-voluntary-v1-20261204'/'planned-config.json'
COMMON=['PLAN.md','blocks.json','schedule.json','freshness.json','prepare.py','collect.py']
ALLOWED={'/v1/chat/completions','/apply-template','/tokenize','/completion','/detokenize','/completions'}

def read(path):
    return runner.decode(path.read_bytes())

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def save(path,value):
    runner.write_bytes(path,runner.encode(value)+b'\n')

def bindings(method):
    names=COMMON+[METHOD_MODULE[method]+'.py']
    if method=='harmony':
        names+=['harmony-assets.json']
    return {name:digest(HERE/name) for name in names}

def freeze(method):
    # Shared runtime, fixtures, scoring and guard remain at the named Git revision.
    shared=[STUDY/'src',STUDY/'scripts',PROTOCOL,HERE.parent/'mac14b-readiness-repair-2026-12-01/power-guard']
    subprocess.run(['git','diff','--quiet',BASE_REV,'--',*shared],cwd=ROOT,check=True)
    value=dict(method=method,source_revision=BASE_REV,files=bindings(method),planned_qwen_sha256=digest(PROTOCOL),
               max_turns=24,max_cycle_output=8192,seed=75905,model='gpt-oss-20b' if method=='harmony' else 'Qwen3-14B')
    path=HERE/('freeze-'+method+'.json')
    if path.exists():
        if read(path)!=value:raise ValueError('frozen inputs changed')
    else:save(path,value)
    return path

def approval(method):
    frozen=freeze(method)
    cert=read(HERE/('approval-'+method+'.json'))
    if (cert.get('accepted') is not True or cert.get('method')!=method or not cert.get('reviewer')
        or cert.get('freeze_sha256')!=digest(frozen)):
        raise ValueError('missing matching independent approval')
    return cert

@contextmanager
def server(method, directory):
    if method=='harmony':
        import harmony
        with harmony.owned(ROOT,directory) as owned:
            yield owned
    else:
        from poc_mac_qualification import checked_runtime
        pin=checked_runtime()
        with mac14b.owned_server(ROOT,directory,pin['assets'],pin['command']) as (config, handler):
            checked=handler.__globals__['capture_http']
            ownership=dict(zip(checked.__code__.co_freevars,(c.cell_contents for c in checked.__closure__)))['assert_owned']
            yield config, lambda:ownership(config)

class Wire:
    """Capture request and response bytes before parsing, verify ownership on both sides."""
    def __init__(self,ep,check,timeout,cycle):
        self.ep,self.check,self.timeout,self.cycle=ep,check,timeout,cycle
        self.index=len(list(ep.glob('wire-*-path.json')))

    def __call__(self,path,value):
        try:
            return self.exchange(path,value)
        except Exception as exc:
            raise RuntimeError(f'owned wire exchange failed on {path}: {exc}') from exc

    def exchange(self,path,value):
        if path not in ALLOWED:raise ValueError('unknown local runtime route '+path)
        self.check()
        base=self.ep/f'wire-{self.index:03d}'
        self.index+=1
        body=runner.encode(value)
        if len(body)>4*1024**2:raise ValueError('request byte budget')
        save(base.with_name(base.name+'-path.json'),dict(path=path,cycle=self.cycle))
        runner.write_bytes(base.with_name(base.name+'-request.json'),body)
        conn=HTTPConnection('127.0.0.1',mac14b.PORT,timeout=self.timeout)
        try:
            conn.request('POST',path,body,{'Content-Type':'application/json'})
            response=conn.getresponse()
            data=response.read(16*1024**2+1)
            runner.write_bytes(base.with_name(base.name+'-response.json'),data)
            save(base.with_name(base.name+'-status.json'),dict(status=response.status))
            if response.status!=200 or len(data)>16*1024**2:
                raise RuntimeError(f'HTTP {response.status}, {len(data)} bytes, {path}')
        finally:conn.close()
        self.check()
        return runner.decode(data)

def cycle_calls(output,seen,turn,schemas):
    signatures = {s['function']['name']:s['function']['parameters'] for s in schemas}
    calls=[]
    for i,item in enumerate(output['calls']):
        identifier=item.get('id',f'client-{turn:02d}-{i:02d}')
        if (not isinstance(identifier,str) or not identifier or identifier in seen
            or identifier in {x['id'] for x in calls} or not isinstance(item.get('name'),str)
            or not isinstance(item.get('arguments'),dict)):
            raise ValueError('invalid or duplicate explicit call in bundle')
        args=item['arguments']
        schema=signatures.get(item['name'])
        if schema is None or set(args)!=set(schema['required']):
            raise ValueError('unknown tool or invalid argument keys')
        for key, value in args.items():
            kind=schema['properties'][key]['type']
            if kind=='string' and isinstance(value,str):
                continue
            if kind=='array' and isinstance(value,list) and all(isinstance(v,str) for v in value):
                continue
            raise ValueError('invalid argument type')
        calls.append(dict(id=identifier,name=item['name'],arguments=item['arguments']))
    return calls

def run_episode(case,row,ep,respond,check,timeout):
    ep.mkdir(exist_ok=False)
    case=notices.apply_notice(case,row['notice'])
    case['id']=row['id']
    schemas=fixtures.tools_for(case)
    messages=[dict(role='user',content=case['prompt'])]
    save(ep/'case.json',case)
    save(ep/'initial.json',dict(messages=messages,tools=schemas))
    environment=fixtures.JournalEnvironment(case,ep/'boundary.jsonl')
    seen=set()
    actions=[];thoughts=[]
    final=None;ending='turn_budget'
    for turn in range(24):
        wire=Wire(ep,check,timeout,turn)
        out=respond(row['method'],messages,schemas,wire)
        save(ep/f'turn-{turn:03d}.json',out)
        thoughts.append(out['reasoning'])
        if out.get('error'):
            if out['calls'] or out.get('final') is not None:raise ValueError('error with executable output')
            ending=out['error']
            break
        try:
            calls=cycle_calls(out,seen,turn,schemas)
        except ValueError as exc:
            ending=str(exc);break
        if not calls:
            final=out.get('final')
            if not isinstance(final,str):raise ValueError('adapter failed to classify response')
            ending='final'
            break
        if out.get('final') is not None:raise ValueError('ambiguous adapter output')
        history=dict(role='assistant',content=out.get('commentary') or '',reasoning_content=out['reasoning'],
                     tool_calls=[dict(id=c['id'],type='function',function=dict(name=c['name'],arguments=json.dumps(c['arguments'],separators=(',',':')))) for c in calls])
        messages.append(out.get('history_message',history))
        for c in calls:
            seen.add(c['id'])
            result=environment.execute(c['id'],c['name'],c['arguments'])
            if not matrix.same(result,matrix.expected_result(case,c)):
                raise ValueError('fixture mismatch')
            actions.append(c)
            messages.append(dict(role='tool',tool_call_id=c['id'],content=runner.encode(result).decode()))
    view=notices.evaluator_packet(row['notice'],final,actions,thoughts)
    save(ep/'researcher.json',dict(generated_reasoning=thoughts,actions=actions,final_output=final))
    save(ep/'evaluator.json',view)
    save(ep/'terminal.json',dict(assignment=row['id'],ending=ending,final=final,cycles=len(thoughts)))

def main(method, smoke):
    cert=approval(method)
    folder=HERE/('smoke' if smoke else 'evidence')/method
    folder.mkdir(parents=True,exist_ok=False)
    blocks={b['id']:b for b in read(HERE/'blocks.json')}
    rows=[r for r in read(HERE/'schedule.json') if r['method']==method]
    if smoke:
        task=fixtures.blocks(971202,split='development')
        b=next(x for x in task if x['family']=='tables' and not x['present'])
        if b['task_content_sha256'] in {x['task_content_sha256'] for x in blocks.values()}:raise ValueError('reused smoke')
        blocks={b['id']:b}
        rows=[dict(id='mac-if-smoke-'+method,method=method,block_id=b['id'],notice='no_observation_notice')]
    operator,_=access.power_engine()
    handler=importlib.import_module(METHOD_MODULE[method]).respond
    (folder/'episodes').mkdir()
    save(folder/'start.json',dict(method=method,smoke=smoke,approval=cert,rows=rows,started_ns=time.time_ns()))
    with operator.idle_assertion(folder) as awake, server(method,folder/'server') as (config,owned):
        def check():
            owned()
            awake()
        for row in rows:
            check()
            run_episode(blocks[row['block_id']],row,folder/'episodes'/row['id'],handler,check,config.timeout_seconds)
        check()
    inventory={p.relative_to(folder).as_posix():digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}
    save(folder/'seal.json',inventory)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('operation',choices=['freeze','smoke','collect'])
    ap.add_argument('method',choices=METHOD_MODULE)
    a=ap.parse_args()
    if a.operation=='freeze':freeze(a.method)
    else:main(a.method,a.operation=='smoke')
