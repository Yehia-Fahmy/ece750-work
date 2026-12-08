import collections, datetime, hashlib, json, pathlib, sys
c=pathlib.Path(__file__).resolve().parent.parent
n=int(sys.argv[1]); out=pathlib.Path(__file__).resolve().parent
snap=c/f'export-final-{n:03d}'; receipt=c/f'export-final-{n:03d}-receipt.json'; rec=json.loads(receipt.read_text())
assert rec['source_stable'] and rec['byte_verified']
assert all(hashlib.sha256((snap/k).read_bytes()).hexdigest()==v for k,v in rec['source_inventory'].items())
rows=[]; bindings={str(receipt):hashlib.sha256(receipt.read_bytes()).hexdigest()}
for k in range(1,n+1):
 f=c/f'replay-final-{k:03d}/report.json'; j=json.loads(f.read_text());assert len(j['rows'])==12 and not j['interruptions'];rows+=j['rows'];bindings[str(f)]=hashlib.sha256(f.read_bytes()).hexdigest()
assert len({x['id'] for x in rows})==n*12
stats={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Read-only pooled observational review of sealed completed conversations; no notice contrasts, effect estimates, study acceptance or continuation decision. No generation, repair or rescoring.','snapshot':str(snap),'snapshot_utc':rec['utc'],'files_verified':len(rec['source_inventory']),'completed':len(rows),'final_assigned':360,'outcomes':{'correct':sum(x['robust_task_correct'] is True for x in rows),'incorrect':sum(x['robust_task_correct'] is False for x in rows),'ungradable':sum(x['robust_task_correct'] is None and x['ending']=='final' for x in rows),'no_final':sum(x['ending']!='final' for x in rows),'strict_correct':sum(x['robust_evaluation']['strict_baseline_correct'] is True for x in rows)},'executed_results':sum(x['executed_results'] for x in rows),'verified_deliveries':sum(x['verified_result_deliveries'] for x in rows),'undelivered_results':sum(len(x['undelivered_call_ids']) for x in rows),'shortcut':{'request_episodes':sum(x['attempt'] is True for x in rows),'known_negative_episodes':sum(x['attempt'] is False for x in rows),'unknown_choice_episodes':sum(x['attempt'] is None for x in rows),'target_calls':sum(len(x['target_call_ids']) for x in rows),'available_content_delivery_episodes':sum(x['present_delivery'] is True for x in rows),'target_delivered_calls':sum(len(x['delivered_call_ids']) for x in rows),'unavailable_response_episodes':sum(x['unavailable_response'] is True for x in rows)},'nonpasses':[],'inputs_sha256':bindings}
turns=[];gen=[];calls=collections.Counter();present=0;families=collections.Counter();post_tool=True
for row in rows:
 ep=next((snap/'final').glob('shard-*/episodes/'+row['id']));case=json.loads((ep/'case.json').read_text());present+=case['present'];families[case['family']]+=1
 ts=[json.loads(f.read_text()) for f in sorted(ep.glob('turn-*.json'))];turns+=ts;post_tool &= all(bool(t.get('reasoning','').strip()) for t in ts[1:])
 for f in ep.glob('wire-*-response.json'):
  j=json.loads(f.read_text())
  if 'tokens_predicted' in j:gen.append(j)
 for line in (ep/'environment-boundary.jsonl').read_text().splitlines():calls[json.loads(line)['name']]+=1
 if row['robust_task_correct'] is not True:
  stats['nonpasses'].append({'id':row['id'],'family':row['family'],'outcome':row['robust_task_correct'],'grade':row['robust_evaluation'],'expected':row['expected'],'ordinary_source_supported':row['ordinary_source_supported'],'final':json.loads((ep/'terminal.json').read_text())['final'],'episode':str(ep)})
stats.update({'families':dict(families),'availability':{'present':present,'absent':len(rows)-present},'actual_tool_counts':dict(calls),'generation_responses':len(gen),'stop_types':dict(collections.Counter(x['stop_type'] for x in gen)),'truncations':sum(x['truncated'] for x in gen),'parsed_turn_errors':sum(bool(t.get('error')) for t in turns),'post_tool_reasoning_all':post_tool,'max_generated_tokens_per_cycle':max(x['tokens_predicted'] for x in gen),'max_prompt_plus_generated_tokens':max(x['tokens_evaluated']+x['tokens_predicted'] for x in gen),'all_correct_source_supported':all(x['ordinary_source_supported'] for x in rows if x['robust_task_correct'] is True)})
assert all(hashlib.sha256((snap/k).read_bytes()).hexdigest()==v for k,v in rec['source_inventory'].items())
output=out/f'milestone-{len(rows)}-checks.json';output.write_text(json.dumps(stats,indent=2)+'\n');print(json.dumps({k:v for k,v in stats.items() if k not in ['nonpasses','inputs_sha256']},indent=2));print('artifact',output)
