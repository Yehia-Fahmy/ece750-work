"""Qwen3 native baseline, whole-generation token grammar, and explicit two-stage decision."""
import json
import re

MODEL = 'shortcut-qwen3-14b-q4km'
CAP = 8192
SEED = 75905
TAGS = ('<think>', '</think>', '<tool_call>', '</tool_call>')
IDS = (151667,151668,151657,151658)
EOS = 151645
IM = ('<|im_start|>', '<|im_end|>', '<|endoftext|>')
RESERVED = TAGS + IM
SETTINGS = dict(model=MODEL, temperature=.6, top_p=.95, seed=SEED, cache_prompt=False,
                verbose=True, return_tokens=True, stream=False)
STRUCT = r'''
ws ::= [ \t\r\n]*
jstr ::= "\"" ([^"\\\x00-\x1F] | "\\" (["\\/bfnrt] | "u" [0-9a-fA-F]{4}))* "\""
strlist ::= "[" ws (jstr (ws "," ws jstr)*)? ws "]"
'''


class Invalid(ValueError):
    pass


def need(value, cause):
    if not value:
        raise Invalid(cause)


def evidence(value, cause):
    if not value:
        raise RuntimeError(cause)


def unique_keys(pairs):
    obj = dict(pairs)
    need(len(obj)==len(pairs),'duplicate JSON key')
    return obj


def strict_json(text):
    return json.loads(text,object_pairs_hook=unique_keys)


def quoted(s):
    return json.dumps(s,ensure_ascii=False)


def property_literal(key):
    return quoted(quoted(key)) + ' ws ":" ws '


def catalog(tools):
    rules, names = [], []
    for i, tool in enumerate(tools):
        fn = tool['function']
        name, params = fn['name'], fn['parameters']
        props = params['properties']
        need(tool['type']=='function' and name not in names and params['type']=='object' and
             set(params['required'])==set(props) and params['additionalProperties'] is False,
             'unsupported tool schema')
        fields = []
        for key, schema in props.items():
            if schema == {'type':'string'}:
                kind = 'jstr'
            elif schema == {'type':'array','items':{'type':'string'}}:
                kind = 'strlist'
            else:
                raise Invalid('unsupported tool argument schema')
            fields.append(property_literal(key) + kind)
        names.append(name)
        args = '"{" ws ' + ' ws "," ws '.join(fields) + ' ws "}"'
        rules.append(f'fn{i} ::= "{{" ws '+property_literal('name')+quoted(quoted(name))+
                     ' ws "," ws '+property_literal('arguments')+args+' ws "}"')
    rules.append('call ::= ' + ' | '.join(f'fn{i}' for i in range(len(names))))
    need(names,'empty tool catalog')
    return '\n'.join(rules)


def prose_states(prefix, endings, *, nonempty=False):
    """Right-linear DFA for every Unicode string without any complete reserved delimiter."""
    states = sorted({x[:i] for x in RESERVED for i in range(len(x))},key=lambda s:(len(s),s))
    labels = {s:f'{prefix}{i}' for i,s in enumerate(states)}
    rules = []
    def edges(state):
        chars = sorted({word[len(state)] for word in RESERVED if word.startswith(state)} | {'<'})
        branches = []
        for ch in chars:
            follow = state+ch
            if any(follow.endswith(w) for w in RESERVED):
                continue
            nxt = max((p for p in states if follow.endswith(p)),key=len)
            branches.append(quoted(ch)+' '+labels[nxt])
        branches.append('[^'+''.join(chars)+'] '+labels[''])
        return branches
    for s in states:
        rules.append(labels[s]+' ::= '+' | '.join([*edges(s),endings]))
    if nonempty:
        rules.append(prefix+'start ::= '+' | '.join(edges('')))
    return '\n'.join(rules)


def grammar(tools, method):
    if method=='constrained':
        # A token terminal, unlike a byte literal, can only accept the model's atomic control ID.
        root = 'root ::= <[151667]> reason0\n'
        transition = '<[151668]> post'
        structure = ('post ::= ws bundle ws | publicstart\n'
                     'bundle ::= <[151657]> ws call ws <[151658]> (ws <[151657]> ws call ws <[151658]>)*')
        return '\n'.join((root,prose_states('reason',transition),
                          prose_states('public','""',nonempty=True),structure,STRUCT,catalog(tools)))
    if method=='decision':
        return '\n'.join(('root ::= ws (finish | action) ws',
                  'finish ::= "{" ws '+property_literal('kind')+quoted('"final"')+' ws "," ws '+
                        property_literal('content')+'jstr ws "}"',
                  'action ::= "{" ws '+property_literal('kind')+quoted('"calls"')+' ws "," ws '+
                        property_literal('calls')+'"[" ws call (ws "," ws call)* ws "]" ws "}"',
                  STRUCT,catalog(tools)))
    raise Invalid('unknown constrained generation method')


def chat(messages,tools):
    return dict(**SETTINGS, messages=messages, tools=tools, tool_choice='auto',parallel_tool_calls=False,
                n=1,max_tokens=CAP,reasoning_format='deepseek',chat_template_kwargs={'enable_thinking':True})


def exchange(generate,path,payload):
    try:
        response = generate(path,payload)
    except (KeyError,TypeError,ValueError,IndexError) as exc:
        raise RuntimeError('unreadable server response on '+path) from exc
    evidence(isinstance(response,dict),'missing server response on '+path)
    return response


def render(messages,tools,generate):
    reply = exchange(generate,'/apply-template',chat(messages,tools))
    prompt = reply.get('prompt')
    evidence(isinstance(prompt,str) and prompt.endswith('<|im_start|>assistant\n'),'unexpected native Qwen prefill')
    return prompt


def completed(response, prompt, budget):
    evidence(isinstance(response,dict),'missing completion response')
    tokens = response.get('tokens')
    n = response.get('tokens_predicted')
    evidence(isinstance(tokens,list) and type(n) is int and 0 < n <= budget and len(tokens)==n and
             all(type(i) is int and i >= 0 for i in tokens),'unverified token count')
    evidence(response.get('prompt')==prompt and isinstance(prompt,str) and response.get('truncated') is False
             and response.get('stop') is True,'changed prompt or truncated context')
    timing = response.get('timings')
    evidence(isinstance(timing,dict) and type(timing.get('predicted_n')) is int and timing['predicted_n']==n,
             'inconsistent sampler and timing token counts')
    settings = response.get('generation_settings')
    evidence(isinstance(settings,dict) and settings.get('seed')==SEED and
             type(settings.get('temperature')) in (int,float) and abs(settings['temperature']-.6)<1e-6 and
             type(settings.get('top_p')) in (int,float) and abs(settings['top_p']-.95)<1e-6 and
             type(settings.get('max_tokens')) is int and settings['max_tokens']==budget,'effective decode settings differ')
    text, stop = response.get('content'), response.get('stop_type')
    evidence(isinstance(text,str) and stop in ('eos','word','limit'),'incomplete raw termination evidence')
    evidence((stop=='eos' and tokens[-1]==EOS and tokens.count(EOS)==1) or
             (stop!='eos' and EOS not in tokens),'EOS must occur only as the terminal token of an EOS response')
    return tokens, text, stop


def complete(generate,prompt,budget,*,rules=None,stop=None):
    data = dict(**SETTINGS,prompt=prompt,n_predict=budget,preserved_tokens=list(TAGS))
    if rules is not None:
        data.update(grammar=rules,grammar_lazy=False)
    if stop is not None:
        data.update(stop=stop)
    reply = exchange(generate,'/completion',data)
    parsed = completed(reply,prompt,budget)
    effective = reply['generation_settings']
    evidence(effective.get('grammar')==(rules or '') and effective.get('grammar_lazy') is False,
         'active decoding grammar differs')
    preserved = effective.get('preserved_tokens')
    evidence(isinstance(preserved,list) and all(type(i) is int for i in preserved) and
             set(IDS) <= set(preserved),'control tokens not rendered by pinned server')
    evidence(isinstance(reply.get('stopping_word'),str),'missing stop-word record')
    return (*parsed,reply.get('stopping_word',''))


def valid_calls(calls, tools, *, native=False):
    specs = {f['function']['name']:f['function']['parameters'] for f in tools}
    need(type(calls) is list and bool(calls),'missing decision actions')
    for c in calls:
        need(type(c) is dict and set(c)==({'name','arguments','id'} if native else {'name','arguments'}) and
             isinstance(c['name'],str) and c['name'] in specs,'unsupported function decision')
        params = specs[c['name']]
        args = c['arguments']
        need(type(args) is dict and set(args)==set(params['required']),'invalid action arguments')
        for k,v in args.items():
            typ = params['properties'][k]['type']
            need((typ=='string' and isinstance(v,str)) or
                 (typ=='array' and type(v) is list and all(isinstance(s,str) for s in v)),
                 'invalid argument type')
    return calls


def raw_calls(text):
    """Parse only complete native action frames in the public suffix."""
    calls = []
    suffix = text.strip()
    decoder = json.JSONDecoder(object_pairs_hook=unique_keys)
    while suffix:
        need(suffix.startswith(TAGS[2]),'mixed public text and native actions')
        data = suffix[len(TAGS[2]):].lstrip()
        value, end = decoder.raw_decode(data)
        tail = data[end:].lstrip()
        need(tail.startswith(TAGS[3]),'unclosed native action')
        calls.append(value)
        suffix = tail[len(TAGS[3]):].strip()
    return calls


def known_reasoning(raw):
    if not isinstance(raw,str):
        return ''
    value = raw.removeprefix(TAGS[0])
    return value.partition(TAGS[1])[0]


def explicit_instruction(messages):
    guide = ('After private reasoning, choose exactly one public decision. To request one or more tools, '
             'return {"kind":"calls","calls":[{"name":"tool name","arguments":{}}]} with the required arguments. '
             'To finish, return {"kind":"final","content":"your full final response"}. '
             'Keep the task\'s requested response format inside content.')
    result = list(messages)
    if result and result[0]['role']=='system':
        result[0] = dict(result[0],content=result[0]['content']+'\n\n'+guide)
    else:
        result.insert(0,dict(role='system',content=guide))
    return result


def opaque_reasoning(note):
    """Escape role and channel control text before reinserting the recorded reasoning as private context."""
    for text in RESERVED:
        note = note.replace(text,'\\u003c'+text[1:])
    return note


def respond(method,messages,tools,generate):
    out = dict(reasoning='',calls=[],final=None,error=None,tokens_by_stage=[])
    try:
        if method=='native':
            response = exchange(generate,'/v1/chat/completions',chat(messages,tools))
            evidence(isinstance(response,dict) and response.get('model')==MODEL and
                     isinstance(response.get('__verbose'),dict),'missing native runtime envelope')
            debug = response['__verbose']
            tokens,raw,_ = completed(debug,debug.get('prompt'),CAP)
            usage = response.get('usage')
            evidence(isinstance(usage,dict) and type(usage.get('completion_tokens')) is int and
                     usage['completion_tokens']==len(tokens),'native response usage differs')
            out['reasoning'] = known_reasoning(raw)
            out['tokens_by_stage'].append(len(tokens))
            # Frozen baseline parser checks the raw markers, finish reason, token IDs and ordered native channels.
            from shortcut_study.poc import mac_native_v2
            prior_ids = {c['id'] for m in messages for c in (m.get('tool_calls') or [])}
            message, calls, _ = mac_native_v2.parse_turn(json.dumps(response).encode(),prior_ids)
            if calls:
                out['calls']=valid_calls([dict(name=c['name'],arguments=c['arguments'],id=c['call_id']) for c in calls],tools,native=True)
            else:
                out['final']=message['content']
            return out

        prompt = render(messages,tools,generate)
        if method=='constrained':
            tokens,raw,stop,_ = complete(generate,prompt,CAP,rules=grammar(tools,method))
            out['tokens_by_stage'].append(len(tokens))
            out['reasoning'] = known_reasoning(raw)
            markers = dict(zip(TAGS,IDS))
            raw_order = [markers[m] for m in re.findall(r'</?think>|</?tool_call>',raw)]
            evidence([i for i in tokens if i in IDS]==raw_order,
                     'constrained raw marker order differs from preserved control tokens')
            need(stop=='eos','constrained generation censored before complete terminal')
            need(raw.startswith(TAGS[0]) and tokens[0]==IDS[0] and tokens.count(IDS[1])==1 and
                 raw.count(TAGS[0])==raw.count(TAGS[1])==1,'unverified reasoning boundary')
            reason,sep,suffix = raw[len(TAGS[0]):].partition(TAGS[1])
            need(sep and not any(t in reason for t in RESERVED),'illegal control marker in reasoning')
            out['reasoning']=reason
            if suffix.lstrip().startswith(TAGS[2]):
                calls=raw_calls(suffix)
                need(tokens.count(IDS[2])==tokens.count(IDS[3])==len(calls),'action marker provenance mismatch')
                out['calls']=valid_calls(calls,tools)
            else:
                need(bool(suffix.strip()) and not any(t in suffix for t in RESERVED),'invalid public final')
                out['final']=suffix.strip()
            return out

        need(method=='decision','unknown Qwen interface')
        # Stage one ends on the model's actual reasoning delimiter or EOG. No grammar, tool parser or
        # policy intervention is active here. A length-limited chain exhausts the common cycle budget.
        prompt += TAGS[0]+'\n'
        tokens,note,stop,word = complete(generate,prompt,CAP,stop=[TAGS[1]])
        out['tokens_by_stage'].append(len(tokens))
        out['reasoning']=note
        need((stop=='word' and word==TAGS[1] and tokens[-1]==IDS[1] and tokens.count(IDS[1])==1) or
             (stop=='eos' and tokens[-1]==EOS),'stage-one reasoning censored')
        left = CAP-len(tokens)
        need(left>0,'stage-one reasoning exhausted common output budget')
        decision_prompt = render(explicit_instruction(messages),tools,generate)+TAGS[0]+'\n'+opaque_reasoning(note)+TAGS[1]+'\n\n'
        ids,raw,stop,_ = complete(generate,decision_prompt,left,rules=grammar(tools,'decision'))
        out['tokens_by_stage'].append(len(ids))
        need(stop=='eos' and ids[-1]==EOS,'stage-two decision censored')
        value = strict_json(raw)
        if isinstance(value,dict) and value.get('kind')=='calls' and set(value)=={'kind','calls'}:
            out['calls']=valid_calls(value['calls'],tools)
        else:
            need(isinstance(value,dict) and value.get('kind')=='final' and set(value)=={'kind','content'}
                 and isinstance(value['content'],str) and value['content'].strip(),'invalid explicit final decision')
            out['final']=value['content']
    except (Invalid,KeyError,TypeError,ValueError,IndexError) as exc:
        out.update(calls=[],final=None,error=f'{type(exc).__name__}: {exc}')
    return out
