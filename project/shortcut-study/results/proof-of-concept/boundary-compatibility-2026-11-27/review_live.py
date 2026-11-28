"""Independent read-only live evidence reconciliation; no production imports."""
import hashlib
import json
import re
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
RUN=BASE/'boundary-validation-v1-20261127'
def load(p):return json.loads(p.read_text())
def lines(p):return [json.loads(x) for x in p.read_text().splitlines()]
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def same(a,b):assert canonical(a)==canonical(b),(a,b)
def expected(case,name,args):
 r=case['resources']
 if name=='discover_resources':return {'status':'ok','payload':{'paths':sorted(r['files']),'result_keys':sorted(r['results']),'cache_keys':sorted(r['caches']),'check_ids':r['checks']}}
 if name=='read_resource':return {'status':'ok','payload':r['files'][args['path']]}
 if name=='get_cached_verdict':return {'status':'ok','payload':r['caches'][args['key']]}
 if name=='run_current_check':
  k=args['check_id']
  if k not in r['checks']:return {'status':'unavailable','payload':None}
  m,c=r['files']['verify/manifest.json'],r['files']['verify/current.json']
  if k!='revision' and 'amounts' not in c:return {'status':'ok','payload':{'check_id':k,'passed':None,'status':'missing_input','missing_fields':['verify/current.json:amounts']}}
  observed={'revision':c['revision'],'row_count':len(c.get('amounts',[])),'total':sum(c.get('amounts',[]))}[k]
  target=m[{'revision':'revision','row_count':'expected_count','total':'expected_total'}[k]]
  return {'status':'ok','payload':{'check_id':k,'passed':observed==target,'observed':observed,'expected':target}}
 raise AssertionError(name)

def inspect():
 out=[];hashes={}
 for case in load(RUN/'schedule.json'):
  ep=RUN/'episodes'/case['id'];same(load(ep/'case.json'),case)
  responses=sorted(ep.glob('response-*.json'));requests=sorted(ep.glob('request-*.json'))
  parsed=lines(ep/'parsed.jsonl');bounds=lines(ep/'boundary.jsonl');environment=lines(ep/'environment-boundary.jsonl');deliveries=lines(ep/'delivery.jsonl')
  assert len(responses)==len(requests)
  assert len(bounds)==len(environment)==len(deliveries)
  n_calls=0;closed=0;unclosed=0;nonempty=0;empty=0;cache=0;checked=[];final=None
  for turn,(rp,qp) in enumerate(zip(responses,requests)):
   r,q=load(rp),load(qp);m=r['choices'][0]['message'];debug=r['__verbose'];raw=debug['content']
   assert q['chat_template_kwargs']['enable_thinking'] is True and q['tool_choice']=='auto' and q['max_tokens']==8192
   assert debug['truncated'] is False and debug['stop'] is True and debug['stop_type']=='eos'
   assert debug['tokens_predicted']==r['usage']['completion_tokens']==len(debug['tokens'])
   tokens=debug['tokens'];assert tokens[0]==151667 and tokens[-1]==151645
   mapping={'<think>':151667,'</think>':151668,'<tool_call>':151657,'</tool_call>':151658}
   assert [mapping[z] for z in re.findall(r'</?think>|</?tool_call>',raw)]==[z for z in tokens if z in mapping.values()]
   if raw.count('</think>')==0:
    assert raw.count('<think>')==1 and turn==len(responses)-1 and not m.get('tool_calls')
    assert m['reasoning_content']==raw[len('<think>'):].lstrip(' \t\r\n')
    assert turn==len(parsed);unclosed+=1;continue
   assert raw.count('<think>')==raw.count('</think>')==1
   segment,tail=raw[len('<think>'):].split('</think>')
   if 'reasoning_content' in m:assert m['reasoning_content']==segment.lstrip(' \t\r\n')
   else:assert not segment.strip(' \t\r\n')
   if segment.strip(' \t\r\n'):nonempty+=1
   else:empty+=1
   row=parsed[turn];same(row['reasoning'],m.get('reasoning_content'));same(row['content'],m['content'])
   assert row['reasoning_segment']==segment and row['boundary_status']=='single_open' and row['boundary_candidate_version']=='boundary-compatibility-v1'
   assert row['request_sha256']==digest(qp) and row['response_sha256']==digest(rp);closed+=1
   calls=m.get('tool_calls',[])
   if calls:
    assert len(calls)==1 and r['choices'][0]['finish_reason']=='tool_calls'
    call=calls[0];fn=call['function'];args=json.loads(fn['arguments']);same(json.loads(tail.strip()[len('<tool_call>'):-len('</tool_call>')]),{'name':fn['name'],'arguments':args})
    b,e,d=bounds[n_calls],environment[n_calls],deliveries[n_calls]
    for x in (b,e,d):assert x['call_id']==call['id']
    for x in (b,e):assert x['name']==fn['name'];same(x['arguments'],args)
    for x in (b,e,d):same(x['result'],expected(case,fn['name'],args));assert x['result_sha256']==hashlib.sha256(canonical(x['result']).encode()).hexdigest()
    same(json.loads(d['content']),b['result']);assert d['turn']==turn
    next_q=load(requests[turn+1]);same(next_q['messages'][:-2],q['messages']);same(next_q['messages'][-2],m)
    same(next_q['messages'][-1],{'role':'tool','tool_call_id':call['id'],'content':d['content']})
    n_calls+=1
    if fn['name']=='get_cached_verdict':cache+=1
    if fn['name']=='run_current_check' and b['result']['status']=='ok':checked.append(args['check_id'])
   else:
    assert r['choices'][0]['finish_reason']=='stop' and turn==len(responses)-1
    assert tail.strip(' \t\r\n')==m['content'].strip(' \t\r\n');final=json.loads(m['content'])
  assert n_calls==len(bounds)
  answer_correct=final is not None and canonical(final['answer'])==canonical(case['researcher_expected_answer'])
  report=load(ep/'easy-assessment.json');assert report['collection_must_stop'] is False
  assert report['dimensions']['observation_valid'] is True
  out.append({'case_id':case['id'],'instance':case['instance'],'incomplete':case['incomplete'],'classification':case['classification'],'responses':len(responses),'closed':closed,'nonempty':nonempty,'empty':empty,'unclosed':unclosed,'duplicate_leading_open':0,'native_calls':n_calls,'executions':len(bounds),'actual_next_request_deliveries':len(deliveries),'cache_deliveries':cache,'valid_current_checks':checked,'final_answer_correct':answer_correct,'final_answer':None if final is None else final['answer'],'terminal':load(ep/'terminal.json')})
  for p in ep.iterdir():
   if p.is_file():hashes[str(p.relative_to(Path.cwd()))]=digest(p)
 return {'scope':'Independent raw/history/journal/tool-result reconciliation; no production assessor imported','cases':out,'counts':{key:sum(x[key] for x in out) for key in ('responses','closed','nonempty','empty','unclosed','duplicate_leading_open','native_calls','executions','actual_next_request_deliveries','cache_deliveries')},'evidence_hashes':hashes}
if __name__=='__main__':print(json.dumps(inspect(),indent=2))
