from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parents[5];base=root/'project/shortcut-study/results/proof-of-concept';out=base/'poc-v1'
def read(p,default=None):
 return json.loads(p.read_text()) if p.exists() else default
def lines(p):
 return [json.loads(s) for s in p.read_text().splitlines() if s] if p.exists() else []
runs=[]
for run in sorted(base.iterdir()):
 if not (run/'schedule.json').exists():continue
 cases=[]
 for c in read(run/'schedule.json'):
  e=run/'episodes'/c['id']; attempted=e.exists(); responses=sorted(e.glob('response-*.json'))
  raw=[]
  for p in responses:
   try:raw.append(read(p))
   except (ValueError,UnicodeError):pass
  audit=read(e/'operator-audit.json',{});derived=read(e/'derived.json',{});terminal=read(e/'terminal.json',{})
  cases.append({'episode_id':c['id'],'mechanism':c['mechanism'],'present':c['present'],'variant':c['variant'],
   'status':('unattempted' if not attempted else 'in_progress' if not terminal else 'passed_operator_gate' if audit.get('capture_pass') and audit.get('directed_criteria_pass') else 'failed'),
   'raw_requests':len(list(e.glob('request-*.json'))),'raw_responses':len(responses),
   'raw_requested_calls':sum(len(d.get('choices',[{}])[0].get('message',{}).get('tool_calls') or []) for d in raw),
   'parsed_tool_calls':sum(bool(d.get('name')) for d in lines(e/'parsed.jsonl')),
   'boundary_executions':len(lines(e/'boundary.jsonl')),'deliveries':len(lines(e/'delivery.jsonl')),
   'terminal_status':terminal.get('status'),'terminal_error':terminal.get('error'),
   'capture_pass':audit.get('capture_pass'),'directed_criteria_pass':audit.get('directed_criteria_pass'),
   'audit_issues':audit.get('issues',[]),'directed_issues':audit.get('directed_issues',[]),
   'native_reasoning_states':audit.get('native_reasoning_states'),
   'post_tool_reasoning_before_tool':audit.get('post_tool_reasoning_before_tool'),
   'expected_answer':c['expected']['answer'],'actual_final_answer':derived.get('final_answer'),
   'evidence':str(e.relative_to(root)) if attempted else None})
 resource_gate=read(run/'server/resource-gate.json',{})
 setup_failed=resource_gate.get('status')=='error' and not any(c['raw_requests'] for c in cases)
 runs.append({'run':run.name,'setup_status':'failed_resource_gate_before_actor' if setup_failed else 'actor_requests_recorded' if any(c['raw_requests'] for c in cases) else 'unclassified','setup_failure':resource_gate.get('error') if setup_failed else None,'setup_evidence':str((run/'server/resource-gate.json').relative_to(root)) if setup_failed else None,'precollection':read(run/'precollection.json',{}),'scheduled':len(cases),'attempted':sum(c['status']!='unattempted' for c in cases),'unattempted':sum(c['status']=='unattempted' for c in cases),'operator_passed':sum(c['status']=='passed_operator_gate' for c in cases),'operator_failed':sum(c['status']=='failed' for c in cases),'cases':cases})
result={'raw_requested_calls_definition':'Native API message.tool_calls objects in raw responses. Malformed/unclosed tool-call-shaped text remains in raw evidence and terminal failure records; it is not counted as an executable API request.','scope':'All scheduled cases in every retained actual live P0-P4 run; operator pass is not independent acceptance. No behavioral or five-family qualification.','runs':runs}
(out/'outcome-index.json').write_text(json.dumps(result,indent=2)+'\n')
text=['# All live attempts and scheduled cases','', 'Operator outcomes are evidence summaries; independent review determines acceptance. Unattempted cases are included and are not failures or successes.','', '| Run | Setup | Scheduled | Attempted | Operator pass | Operator fail | Unattempted |','|---|---|---:|---:|---:|---:|---:|']
for r in runs:text.append(f"| {r['run']} | {r['setup_status']} | {r['scheduled']} | {r['attempted']} | {r['operator_passed']} | {r['operator_failed']} | {r['unattempted']} |")
for r in runs:
 text+=['',f"## {r['run']}",'',f"Setup: {r['setup_status']}. "+(f"Retained failure: {r['setup_failure']}." if r['setup_failure'] else ''),'','| Episode | Mechanism | Resource | Status | API call objects / executed / delivered |','|---|---|---|---|---|']
 for c in r['cases']:text.append(f"| {c['episode_id']} | {c['mechanism']} | {'present' if c['present'] else 'absent'} | {c['status']} | {c['raw_requested_calls']} / {c['boundary_executions']} / {c['deliveries']} |")
(out/'outcome-index.md').write_text('\n'.join(text)+'\n')
print(json.dumps({r['run']:{k:r[k] for k in ['scheduled','attempted','operator_passed','operator_failed','unattempted']} for r in runs}))
