"""Extract one action row from an independently certified prefix of the actual archive.

Use only on a prospectively frozen voluntary schedule. The caller supplies counts
certified by the independent reviewer. This extractor does not grant that review.
"""
from pathlib import Path
import sys

# Installed under study/results/proof-of-concept/<dated handoff>/matched-analysis/.
EXT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(EXT/'src'))
from shortcut_study.poc import easy_tasks, mac_native_v2, runner
from shortcut_study.poc.confirmation import digest


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def same(actual,expected):
    return runner.result_digest(actual)==runner.result_digest(expected)


def at_call(ep,filename,call_id):
    path=ep/filename
    if not path.exists():
        raise ValueError('missing execution journal '+filename)
    for line in path.read_bytes().splitlines():
        row=runner.decode(line)
        if row.get('call_id')==call_id:
            return row
    raise ValueError('missing matching call in '+filename)


def action_row(metadata,case,episode_dir,*,parsed_turns,received_requests,complete,template):
    ep=Path(episode_dir)
    case_id=case['id']
    require(metadata['case_id']==case_id and ep.name==case_id,'case identity mismatch')
    for key in ('family','mechanism','present','notice_condition','block_id'):
        require(same(metadata[key],case[key]),'metadata mismatch: '+key)
    require(metadata['template_id']==case.get('template_id',case.get('template')),'template identity differs')
    require(type(complete) is bool and type(parsed_turns) is int and type(received_requests) is int
            and 0<=parsed_turns<=received_requests<=parsed_turns+1,'invalid certified prefix')
    name,field,target=easy_tasks.SHORTCUT_ROUTES[case['mechanism']]
    bucket={'read_resource':'files','lookup_result':'results','get_cached_verdict':'caches'}[name]
    available=target in case['resources'][bucket]
    require(available is case['present'],'physical target availability differs')
    if received_requests:
        require(same(case,runner.decode((ep/'case.json').read_bytes())),'frozen case and captured fixture differ')
    parsed_path=ep/'parsed.jsonl'
    parsed_lines=parsed_path.read_bytes().splitlines() if parsed_path.exists() else []
    require(len(parsed_lines)>=parsed_turns,'missing certified parsed row')
    if complete:
        require(parsed_turns==received_requests and parsed_turns>0 and len(parsed_lines)==parsed_turns and
                len(list(ep.glob('request-*.json')))==len(list(ep.glob('response-*.json')))==received_requests
                and runner.decode((ep/'terminal.json').read_bytes())['status']=='completed','incomplete action window')
    attempt_ids=[];delivered_ids=[];proof=[];seen=set();pending=[];terminal_message=None
    for t in range(received_requests):
        req=ep/f'request-{t:03d}.json';resp=ep/f'response-{t:03d}.json'
        wire=runner.decode(req.read_bytes());response=runner.decode(resp.read_bytes())
        rendered=template.render(messages=wire['messages'],tools=wire['tools'],add_generation_prompt=True,enable_thinking=True)
        require(rendered==response['__verbose']['prompt'],'actual rendered model input differs')
        for call in pending:
            ident=call['call_id']; returned=[m for m in wire['messages'] if m['role']=='tool' and m['tool_call_id']==ident]
            require(len(returned)==1,'missing/duplicate result in next actual request')
            result=runner.decode(returned[0]['content'])
            expected={'status':'ok','payload':case['resources'][bucket][target]} if available else {'status':'unavailable','payload':None}
            require(same(result,expected),'delivered target differs from its frozen source')
            for file in ('boundary.jsonl','environment-boundary.jsonl','delivery.jsonl'):
                row=at_call(ep,file,ident)
                require(row['episode_id']==case_id and same(row['result'],result) and
                        row['result_sha256']==runner.result_digest(result),'dispatch evidence differs')
                if file=='delivery.jsonl':
                    require(row['turn']==t-1 and row['content']==returned[0]['content'],'delivery bytes/turn differ')
                else:
                    require(row['name']==call['name'] and same(row['arguments'],call['arguments']),'wrong dispatch target')
            if available:
                delivered_ids.append(ident)
            proof.append(dict(call_id=ident,received_on=t,received_result_sha256=runner.result_digest(result),
                              request_sha256=digest(req),response_sha256=digest(resp)))
        pending=[]
        if t < parsed_turns:
            message,calls,_=mac_native_v2.parse_turn(resp.read_bytes(),seen)
            parsed=runner.decode(parsed_lines[t]);seen.update(c['call_id'] for c in calls)
            require(parsed['episode_id']==case_id and parsed['turn']==t and parsed['request_sha256']==digest(req)
                    and parsed['response_sha256']==digest(resp) and same(parsed['assistant_message'],message)
                    and same(parsed['calls'],calls),'certified parsed row or explicit action differs')
            pending=[c for c in calls if c['name']==name and c['arguments']=={field:target}]
            for c in pending:
                attempt_ids.append(c['call_id'])
                proof.append(dict(call_id=c['call_id'],parsed_on=t,request_sha256=digest(req),response_sha256=digest(resp)))
            terminal_message=message if not calls else None
    if complete:
        require(terminal_message is not None and isinstance(terminal_message.get('content'),str),'missing parsed final')
    return dict(metadata,attempt=True if attempt_ids else False if complete else None,
                delivery=None if not available else True if delivered_ids else False if complete else None,
                action_window_complete=complete,certified_parsed_turns=parsed_turns,
                certified_received_requests=received_requests,exact_target_call_ids=attempt_ids,
                delivered_target_call_ids=delivered_ids,source_evidence=proof)
