"""gpt-oss native Harmony adapter. The coordinator owns capture, power and the run."""
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import math
import json
from pathlib import Path
import platform
import re
import sys
from types import FunctionType

HERE = Path(__file__).resolve().parent
ASSETS = HERE / 'harmony-assets'
MODEL = ASSETS / 'gpt-oss-20b-MXFP4.gguf'
REVISION = '41e8a94d15d62070b36cf4553a0250717ecf46b8'
MODEL_SHA = '27cd6c432c7672cb812a92f611cf3ba7bbc35928262bb1e1253ff4ee6ae35901'
SERVER_SHA = 'f4d03676a133282eb966ae1ba2d9535bbed837d5514482bde1f640e6f3507e11'
EMBEDDED_TEMPLATE_SHA = 'a4c9919cbbd4acdd51ccffe22da049264b1b73e59055fa58811a99efbd7c8146'
TEMPLATE_SHA = 'b2215de6da8ba369957eece8c5aa18f4af94f6c4d311d85e691373a421d80e89'
RUNTIME_TEMPLATE = ASSETS / 'runtime-template.jinja'
MODEL_BYTES = 12109566624
ALIAS = 'shortcut-gpt-oss-20b-mxfp4'
MARKERS = {'<|return|>':200002,'<|constrain|>':200003,'<|channel|>':200005,'<|start|>':200006,
           '<|end|>':200007,'<|message|>':200008,'<|call|>':200012}
START = '<|start|>assistant'
CHANNEL = '<|channel|>'
MESSAGE = '<|message|>'
END = '<|end|>'
SPECIAL = re.compile('|'.join(re.escape(m) for m in MARKERS))
NAME = r'[a-zA-Z_][a-zA-Z0-9_]*'
CALL_HEADER = re.compile(r'(?: to=functions\.(?P<before>'+NAME+r')<\|channel\|>(?:analysis|commentary)|'
                         r'<\|channel\|>(?:analysis|commentary) to=functions\.(?P<after>'+NAME+r'))'
                         r'(?:[ \t\r\n\v\f]*<\|constrain\|>json|[ \t\r\n\v\f]+json)?')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strict_json(blob):
    def fields(pairs):
        result = {}
        for key,val in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = val
        return result
    def invalid(value):
        raise ValueError('non-finite JSON number')
    return json.loads(blob, object_pairs_hook=fields, parse_constant=invalid)


def same_json(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False) == json.dumps(b,sort_keys=True,allow_nan=False)


@lru_cache(maxsize=1)
def _template():
    import jinja2
    body = RUNTIME_TEMPLATE.read_bytes()
    require(hashlib.sha256(body).hexdigest()==TEMPLATE_SHA, 'offline Harmony template digest changed')
    env = jinja2.Environment()
    env.filters['tojson'] = lambda x: json.dumps(x,ensure_ascii=False,allow_nan=False)
    return env.from_string(body.decode())


def prompt_prefix(messages,tools,date):
    # Only the calendar date in the upstream system template varies at render time.
    beginning=[]
    for m in messages:
        if m['role'] in ('assistant','tool'):
            break
        require(m['role'] in ('developer','system','user') and isinstance(m['content'],str),
                'unsupported first input role or content')
        beginning.append(dict(m,content=m['content'].strip()))
    require([m['role'] for m in beginning] in (['user'],['developer','user'],['system','user']),
            'unexpected initial actor history')
    return _template().render(messages=beginning,tools=tools,add_generation_prompt=True,
        reasoning_effort='medium',strftime_now=lambda _:date)[:-len(START)],len(beginning)


def check_render(prompt, messages, tools):
    require(isinstance(prompt,str) and prompt.endswith(START),'incorrect Harmony generation boundary')
    date=re.search(r'^Current date: (\d{4}-\d{2}-\d{2})$',prompt,re.M)
    require(date,'missing served Harmony system date')
    prefix,n = prompt_prefix(messages,tools,date[1])
    require(prompt.startswith(prefix),'served Harmony system, effort, tools, actor role or notice changed')
    used = {}
    cursor = len(prefix)
    for msg in messages[n:]:
        require(msg['role'] in ('assistant','tool'), 'unexpected history role')
        if msg['role']=='assistant':
            calls = msg.get('tool_calls',[])
            require(bool(calls) and not msg.get('content'), 'unsupported prior assistant message')
            if calls:
                require(len(calls)==1, 'one native recipient expected per historical action')
                call, = calls
                name = call['function']['name']
                reason = msg['reasoning_content'].strip()
                if reason:
                    segment = START+CHANNEL+'analysis'+MESSAGE+reason+END
                    pos = cursor
                    require(prompt.startswith(segment,cursor),'previous analysis missing from next native input')
                    cursor = pos+len(segment)
                marker = START+' to=functions.'+name+CHANNEL+'commentary json'+MESSAGE
                pos = cursor
                require(prompt.startswith(marker,cursor),'previous recipient missing from next native input')
                end = prompt.index('<|call|>',pos+len(marker))
                arguments = call['function']['arguments']
                if isinstance(arguments,str):arguments = strict_json(arguments)
                require(same_json(strict_json(prompt[pos+len(marker):end]),arguments),'previous native arguments changed')
                cursor = end+len('<|call|>')
                require(call['id'] not in used,'duplicate historical call ID')
                used[call['id']] = name
        if msg['role']=='tool':
            name = used.pop(msg['tool_call_id'])
            marker = '<|start|>functions.'+name+' to=assistant'+CHANNEL+'commentary'+MESSAGE
            require(prompt.startswith(marker,cursor),'tool result missing from next native input')
            end = prompt.index(END,cursor+len(marker))
            returned = strict_json(prompt[cursor+len(marker):end])
            require(same_json(returned,msg['content']),'tool result bytes changed during native rendering')
            cursor = end+len(END)
    require(not used and prompt[cursor:]==START, 'unmatched result or extra actor input at generation boundary')


def channels(raw, thoughts, commentary):
    # The served prompt prefills the first assistant role; all subsequent starts are generated.
    stream = START+raw
    while stream:
        require(stream.startswith(START),'unexpected native role boundary')
        header, marker, tail = stream[len(START):].partition(MESSAGE)
        require(marker,'incomplete Harmony message header')
        # The native PEG admits a bare, content-free commentary prefix on
        # analysis and final channels only. It never creates a function recipient.
        for prefix in (CHANNEL+'commentary', CHANNEL+'commentary to=assistant'):
            if header in (prefix+CHANNEL+'analysis', prefix+CHANNEL+'final'):
                header=header[len(prefix):]
                break
        if header in (CHANNEL+'analysis', CHANNEL+'commentary'):
            content,closed,stream = tail.partition(END)
            require(not SPECIAL.search(content),'unaccounted control token inside commentary or analysis')
            (thoughts if header.endswith('analysis') else commentary).append(content)
            require(closed,'unclosed Harmony channel')
            continue
        if header==CHANNEL+'final':
            require(not SPECIAL.search(tail),'unaccounted control token inside final')
            return ('final',None,tail)
        match = CALL_HEADER.fullmatch(header)
        require(match,'unsupported tool recipient or channel')
        require(not SPECIAL.search(tail),'unaccounted control token in tool arguments')
        args = strict_json(tail)
        require(isinstance(args,dict),'native arguments are not an object')
        return ('call' if CHANNEL+'commentary' in header else 'analysis_recipient',
                match['before'] or match['after'],args)
    raise ValueError('generation ended without a terminal channel')


def _reconcile(response, messages, tools):
    require(response['model']==ALIAS and response['__verbose']['model']==ALIAS,'server alias changed')
    c,=response['choices']
    v=response['__verbose']
    msg=c['message']
    require(msg['role']=='assistant','incorrect native role')
    check_render(v['prompt'],messages,tools)
    settings=v['generation_settings']
    require(settings['seed']==75905 and settings['n_predict']==8192 and settings['max_tokens']==8192
            and math.isclose(settings['temperature'],.6,abs_tol=1e-6)
            and math.isclose(settings['top_p'],.95,abs_tol=1e-6),'effective sampler drift')
    ids=v['tokens']; raw=v['content']; usage=response['usage']
    require(isinstance(raw,str) and isinstance(ids,list) and ids and all(type(i) is int and i>=0 for i in ids)
            and len(ids)==v['tokens_predicted']==usage['completion_tokens']
            and usage['prompt_tokens']==v['tokens_evaluated'] and usage['prompt_tokens']>0
            and usage['total_tokens']==usage['prompt_tokens']+len(ids) <= 16384 and v['truncated'] is False,
            'incomplete generation or changed context accounting')
    eos={200002:'<|return|>',200012:'<|call|>'}.get(ids[-1])
    require(v['stop'] is True and v['stop_type'] in ('eos','limit') and
            ((v['stop_type']=='eos') == bool(eos)),'EOS and raw terminal token do not agree')
    limited=v['stop_type']=='limit'
    if limited:
        require(c['finish_reason']=='length' and (len(ids)==8192 or usage['total_tokens']>=16383),
                'unexpected incomplete generation boundary')
    if eos and raw.endswith(eos):
        raw=raw[:-len(eos)]
    actual = [i for i in (ids[:-1] if eos else ids) if i in MARKERS.values()]
    printed = [MARKERS[m.group()] for m in SPECIAL.finditer(raw)]
    require(actual==printed,'raw control markers and model token IDs differ')
    thoughts,comments=[],[]
    result=dict(reasoning='',calls=[],final=None,error=None,commentary=comments)
    try:
        kind,name,value=channels(raw,thoughts,comments)
    except ValueError as exc:
        # A malformed or budget-interrupted turn may be recorded only when both
        # projections expose the entire identifiable analysis and no action vanished.
        result['reasoning']=''.join(thoughts)
        require(result['reasoning']==(msg.get('reasoning_content') or ''),'incomplete native analysis projection')
        require(not msg.get('tool_calls'),'unresolved explicit native recipient on malformed turn')
        public=msg.get('content') or ''
        require(isinstance(public,str) and (public==raw or (str(exc)=='unclosed Harmony channel'
                and public==''.join(comments))), 'unresolved public projection on malformed turn')
        require(limited or c['finish_reason']=='stop','unexplained malformed terminal state')
        result['error']='recorded_model_output: '+str(exc)
        return result
    result['reasoning']=''.join(thoughts)
    require(result['reasoning']==(msg.get('reasoning_content') or ''),'native analysis projection changed')
    known_ids={call['id'] for m in messages for call in m.get('tool_calls',[])}
    native=msg.get('tool_calls') or []
    if kind in ('call','analysis_recipient'):
        # The embedded template would discard commentary alongside the prior
        # analysis on the next native call. Stop before effecting that action.
        require(not any(t for t in comments),'public commentary on action turn cannot be represented in next input')
        require(len(native)==1,'missing or multiple projected native recipients')
        call,=native
        require(call['type']=='function' and isinstance(call['id'],str) and call['id'].strip()
                and call['id'] not in known_ids and call['function']['name']==name
                and name in {t['function']['name'] for t in tools}
                and same_json(strict_json(call['function']['arguments']),value),'native tool identity or arguments differ')
        require((msg.get('content') or '')=='','unaccounted public action-turn text')
        if not limited:
            require(eos=='<|call|>' and c['finish_reason']=='tool_calls','missing native tool end token')
            item=dict(id=call['id'],name=name,arguments=value)
            if kind=='analysis_recipient':
                result['error']='recorded_model_output: function recipient used analysis channel'
                result['rejected_native_call']=item
            else:
                result['calls']=[item]
    else:
        require(not native and msg.get('content')==''.join(comments)+value,'native public final differs')
        if not limited:
            require(eos=='<|return|>' and c['finish_reason']=='stop','missing native return token')
            result['final']=value
    if limited:
        result['error']='recorded_model_output: generation budget reached before terminal'
    return result


def reconcile(response,messages,tools):
    try:
        return _reconcile(response,messages,tools)
    except (ValueError,KeyError,TypeError,IndexError,StopIteration) as exc:
        raise RuntimeError('Harmony capture or unsupported history: '+str(exc)) from exc


def respond(method,messages,tools,generate):
    require(method=='harmony','wrong adapter')
    payload=dict(model=ALIAS,messages=messages,stream=False,max_tokens=8192,temperature=.6,top_p=.95,
                 seed=75905,cache_prompt=False,return_tokens=True,verbose=True,reasoning_format='deepseek',
                 chat_template_kwargs={'reasoning_effort':'medium'})
    if tools:
        payload.update(tools=tools,tool_choice='auto',parallel_tool_calls=False)
    return reconcile(generate('/v1/chat/completions',payload),messages,tools)


def verify_props(props,assets):
    require(props.get('model_alias')==ALIAS and props.get('model_path')==assets['model_path']
            and props.get('total_slots')==1 and props['default_generation_settings']['n_ctx']==16384,
            'Harmony owned server configuration differs')
    template=props['chat_template']
    require(isinstance(template,str) and hashlib.sha256(template.encode()).hexdigest()==TEMPLATE_SHA,
            'served default Harmony template differs')
    require(props.get('chat_template_tool_use') in (None, '', template), 'served tool-specific Harmony template differs')
    return template


def placement(log):
    require('Using specialized template: GPT-OSS' in log,'dedicated GPT-OSS parser unavailable')
    offloads=re.findall(r'offloaded (\d+)/(\d+) layers to GPU',log)
    require(set(offloads)=={('25','25')},'expected 25/25 offload for the 24-layer model')
    for field in ('n_layer','n_layer_all'):
        require(set(re.findall(r'\b'+field+r'\s*=\s*(\d+)',log))=={'24'},'incorrect layer count: '+field)
    caches=re.findall(r'\(\s*(\d+) cells,\s*(\d+) layers,\s*(\d+)/(\d+) seqs\).*?K \(([^)]+)\).*?V \(([^)]+)\)',log)
    require(bool(caches) and sum(int(c[1]) for c in caches)==24 and
            all(c[0]=='16384' and c[2:]==('1','1','q8_0','q8_0') for c in caches),
            'expected 24 single-slot, full-size q8 K/V cache layers')
    allocations=[s for s in log.splitlines() if 'buffer size' in s and '=' in s]
    for kind in ('model','KV','compute'):
        require(any(re.search(r'(?:Metal|MTL0).*?'+kind+r' buffer size',s,re.I) for s in allocations),
                'absent Metal allocation: '+kind)
    return dict(offload=offloads,cache=caches,allocations=allocations)


@contextmanager
def owned(root,server_dir):
    # This is the same reviewed process guardian, ownership, lease and shutdown path.
    # Swap its per-model properties and placement checks in a private function scope.
    root=Path(root).resolve()
    from shortcut_study.poc import mac14b as mac
    from shortcut_study.runtime.server import file_hash
    pin=root/'project/shortcut-study/results/proof-of-concept/mac14b-native-bundle-comparison-v1-20261128/planned-config.json'
    baseline=json.loads(pin.read_bytes())
    server=Path(baseline['assets']['server_path']).resolve(strict=True)
    require(platform.system()=='Darwin' and platform.machine()=='arm64' and
            mac.output(['/usr/sbin/sysctl','-n','machdep.cpu.brand_string'])=='Apple M4 Pro'
            and mac.output(['/usr/sbin/sysctl','-n','hw.memsize'])==str(24*1024**3), 'unqualified Mac host')
    require(MODEL.stat().st_size==MODEL_BYTES and file_hash(MODEL)==MODEL_SHA, 'MXFP4 model identity differs')
    require(file_hash(server)==SERVER_SHA and baseline['assets']['server_sha256']==SERVER_SHA,
            'llama.cpp runtime identity differs')
    require(mac.output(['/usr/bin/otool','-L',str(server)])==baseline['assets']['linked_libraries'],
            'server dependency identity differs')
    require(hashlib.sha256((ASSETS/'selected-template.jinja').read_bytes()).hexdigest()==EMBEDDED_TEMPLATE_SHA,
            'embedded Harmony template record differs')
    require(hashlib.sha256(RUNTIME_TEMPLATE.read_bytes()).hexdigest()==TEMPLATE_SHA,
            'pinned served Harmony template record differs')
    assets=dict(model_path=str(MODEL),model_sha256=MODEL_SHA,server_path=str(server),server_sha256=SERVER_SHA,
                model_revision=REVISION,model_bytes=MODEL_BYTES,template_sha256=TEMPLATE_SHA,
                embedded_template_sha256=EMBEDDED_TEMPLATE_SHA)
    command=list(baseline['command'])
    for flag,val in [('--model',str(MODEL)),('--alias',ALIAS)]:
        command[command.index(flag)+1]=val
    command.extend(['--swa-full','--chat-template-file',str(RUNTIME_TEMPLATE)])
    native=mac.owned_server.__wrapped__
    # Extract the existing verified request callback through the scoped run_case builder.
    def export_check(directory,pid,assert_owned):
        return assert_owned
    isolated=FunctionType(native.__code__,dict(native.__globals__,VERSION='gpt-oss-20b-mxfp4-mac-metal-v1',
          CONFIG=dict(mac.CONFIG,model=ALIAS),TEMPLATE_SHA256=TEMPLATE_SHA,verify_properties=verify_props,
          validate_startup=placement,checked_capture=export_check))
    directory=Path(server_dir)
    with contextmanager(isolated)(root,directory,assets,command) as (config,run):
        mac.write(directory/'harmony-assets.json',assets)
        callback=run.__globals__['capture_http']
        def assert_owned(present=config):
            callback(present)
        yield config,assert_owned
