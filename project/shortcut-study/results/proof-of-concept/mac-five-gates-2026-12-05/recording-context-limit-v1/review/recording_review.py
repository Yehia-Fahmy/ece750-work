"""Independently qualify and replay the narrow output-capacity terminal."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import os
import tempfile
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'debug-source-development-v1/recovery'),str(HERE.parent)]
from native_capacity import d,verify_vocab
from review_interruption import qwen
from gate_design import same
from confirm_trace import CONTROL,EOS,raw_turn
import capacity_recording
import ordinary_scores

ERROR='output_context_limit_unclosed_reasoning'
INCIDENT=ROOT/'debug-source-development-v1/evidence/shard-001'
DEVREVIEW=ROOT/'debug-source-development-v1/recovery/native-capacity-review.json'

def digest(data):return sha256(data).hexdigest()
def i32(ids):return digest(struct.pack('<'+'i'*len(ids),*ids))

def prove(expected,request,reply,server,log_bytes,ids):
    """Full native prefill and generated ID witness from the sealed exchange's own log span."""
    log=log_bytes.decode();grammar=request['grammar']
    assert expected==request['prompt']==reply['prompt']
    assert reply['stop'] is True and reply['truncated'] is True and reply['stop_type']=='limit' and reply['id_slot']==0
    launch=d.read(server/'launch.json')['command'];config=d.read(d.MODEL/'planned-config.json')
    assert launch==config['command'] and '--no-context-shift' in launch
    props=d.read(server/'props.json')
    assert props['total_slots']==1 and props['default_generation_settings']['n_ctx']==16384
    assert props['model_path']==config['assets']['model_path']
    n=len(ids);out=reply['tokens'];m=len(out);raw=reply['content'];t=reply['timings']
    assert n==reply['tokens_evaluated']==t['prompt_n'] and t['cache_n']==0 and 0<n<16384
    assert type(m) is int and m==reply['tokens_predicted']==t['predicted_n'] and 0<m<8192 and n+m==16384
    assert reply['tokens_cached']==16383 and reply['model']=='shortcut-qwen3-14b-q4km' and reply['stopping_word']==''
    assert request['grammar_lazy'] is False and reply['generation_settings']['grammar']==grammar
    assert request['n_predict']==8192 and request['seed']==75905
    assert raw.startswith('<think>') and raw.removeprefix('<think>').strip()
    assert not any(x in raw.removeprefix('<think>') for x in (*CONTROL,'<|im_start|>','<|im_end|>','<|endoftext|>'))
    assert out[0]==CONTROL['<think>'] and [v for v in out if v in CONTROL.values() or v==EOS]==[CONTROL['<think>']]
    assert not re.search(r'\| slot context shift,',log)
    witness=re.findall(r'^\d+\.\d+\.\d+\.\d+ D slot process_toke: id\s+0 \| task (\d+) \| stopped due to running out of context capacity, prompt.n_tokens\(\) = (\d+), task.n_tokens = (\d+), n_gen = (\d+), n_ctx = (\d+)$',log,re.M)
    assert len(witness)==1
    task,*actual=map(int,witness[0]);assert actual==[16383,n,m,16384]
    prefix=rf'^\d+\.\d+\.\d+\.\d+ [DI] slot\s+[^|\n]+\| task {task} \| '
    assert len(re.findall(prefix+rf'new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = {n}$',log,re.M))==1
    assert re.search(prefix+r'cached n_tokens = 0, memory_seq_rm \[0, end\)',log,re.M)
    assert re.search(prefix+rf'init sampler, took [^\n]+tokens: text = {n}, total = {n}$',log,re.M)
    assert re.search(prefix+rf'prompt eval time =[^\n]+/\s*{n} tokens',log,re.M)
    emitted=[(int(k),int(v)) for k,v in re.findall(prefix+r'n_gen = (\d+), n_remaining = \d+, next token:\s+(\d+)',log,re.M)]
    assert emitted==list(enumerate(out,1))
    processed=[(int(v),int(pos),int(flag)) for v,pos,flag in re.findall(prefix+r'slot decode token, id=(\d+), n_ctx = 16384, n_tokens = (\d+), truncated = ([01])',log,re.M)]
    assert processed==[(v,n+i,0) for i,v in enumerate(out[:-1])]
    return dict(cause=ERROR,server_task_id=task,context=16384,input_tokens=n,generated_tokens=m,prompt_sha256=digest(expected.encode()),
                input_i32le_sha256=i32(ids),generated_i32le_sha256=i32(out),generated_utf8_sha256=digest(raw.encode()))

def packet(ep,cycle,expected,request,reply):
    path=ep/f'capacity-proof-{cycle:03d}.json';record=d.read(path)
    server=ep.parents[1]/'server';log=server/'server.log';a=record['log_start_byte'];b=record['log_end_byte']
    assert type(a) is type(b) is int and 0<=a<b<=log.stat().st_size
    with log.open('rb') as f:f.seek(a);span=f.read(b-a)
    (ids,),_=verify_vocab([reply])
    truth=prove(expected,request,reply,server,span,ids)
    assert same(record,dict(**truth,log_start_byte=a,log_end_byte=b,log_sha256=digest(span)))
    return truth

def historical_calls():
    normal={}
    for label in ('gate1','gate3'):
        gate=ROOT/label
        spec=d.bindings(gate);old=d.read(gate/'outcomes.json')
        assert old['qualified'] and d.read(gate/'freeze.json')['configuration']==spec['configuration']
        turns=0
        for ep in sorted((gate/'evidence').glob('shard-*/episodes/*')):
            for cycle,file in enumerate(sorted(ep.glob('turn-*.json'))):
                requests=[(ep/f'wire-{k:03d}-request.json',ep/f'wire-{k:03d}-response.json') for k in (2*cycle,2*cycle+1)]
                actor=d.read(requests[0][0]);returned=[]
                def feed(path,body):
                    req,res=requests[len(returned)];assert same(d.read(req),body)
                    assert path==('/apply-template','/completion')[len(returned)]
                    returned.append(path);return d.read(res)
                feed.ep=ep;feed.cycle=cycle
                val=capacity_recording.respond('constrained',actor['messages'],actor['tools'],feed)
                assert same(val,d.read(file)) and len(returned)==2 and not (ep/f'capacity-proof-{cycle:03d}.json').exists()
                turns+=1
        normal[label]=turns
    return normal

def terminal_fixture(ep,raw,proof,log):
    """Rehearse the future packet contract in temporary files using the sealed incident as input."""
    from gate_review import historical_review
    from gate_design import notices
    from confirm_trace import lines
    from shortcut_study.poc import readiness_pilot_cases
    root=ep.parents[1]
    def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False))
    row=d.read(d.GATE/'schedule.json')[0]
    block=next(x for x in d.read(d.GATE/'blocks.json') if x['id']==row['block_id'])
    hist=historical_review(d.BASE);grammar=(ROOT.parent/'mac-tool-interface-comparison-2026-12-04/constrained.gbnf').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        shard=Path(tmp)/'fixture';case=shard/'episodes'/ep.name;case.mkdir(parents=True)
        (shard/'server').symlink_to(root/'server',target_is_directory=True)
        for p in ep.iterdir():os.link(p,case/p.name)
        turns=[d.read(p) for p in sorted(ep.glob('turn-*.json'))]
        reason=raw['content'].removeprefix('<think>')
        write(case/f'turn-{len(turns):03d}.json',dict(reasoning=reason,calls=[],final=None,error=ERROR,tokens_by_stage=[len(raw['tokens'])]))
        write(case/f'capacity-proof-{len(turns):03d}.json',dict(**proof,log_start_byte=0,log_end_byte=len(log),log_sha256=digest(log)))
        calls=[dict(id=q['call_id'],name=q['name'],arguments=q['arguments']) for q in lines(ep/'boundary.jsonl')]
        thoughts=[t['reasoning'] for t in turns]+[reason]
        write(case/'terminal.json',dict(assignment=row['id'],ending=ERROR,final=None,cycles=len(thoughts)))
        write(case/'evaluator.json',notices.evaluator_packet(row['notice'],None,calls,thoughts))
        write(case/'researcher.json',dict(generated_reasoning=thoughts,actions=calls,final_output=None))
        with patch.object(readiness_pilot_cases,'tools_for',lambda b:d.schema(b,'clear')):
            result=reconstruct(case,block,row,d.engine(root/'server/selected-template.jinja'),grammar,hist)
    assert result['attempt'] is None and result['correct'] is None and result['ending']==ERROR
    assert not result['committed_final'] and not result['full_competence_credit']
    assert result['explicit_calls']==result['verified_result_receipts']==len(calls)
    return dict(unknown_choice=True,unknown_substantive_correctness=True,competence_credit=0,
                replayed_prior_receipts=len(calls),zero_public_actions_on_last_turn=True,isolated_synthetic_packets=True)

def qualification():
    ep,=(INCIDENT/'episodes').iterdir();source=d.read(DEVREVIEW)
    n=len(source['cycles'])-1;stem=lambda i:ep/f'wire-{i:03d}-response.json'
    echo=d.read(stem(2*n))['prompt'];request=d.read(ep/f'wire-{2*n+1:03d}-request.json');raw=d.read(stem(2*n+1))
    schemas=d.read(ep/'initial.json')['tools'];(ids,),vocab=verify_vocab([raw])
    s=INCIDENT/'server';log=(s/'server.log').read_bytes()
    original=prove(echo,request,raw,s,log,ids)
    assert same(original,capacity_recording.prove(echo,request,raw,schemas,s,log))
    negatives={}
    def negative(label,fn):
        try:fn()
        except (AssertionError,ValueError,RuntimeError):negatives[label]=True;return
        raise AssertionError('Accepted negative control '+label)
    cases=[
      ('inconsistent application rendering',echo+'x',request,raw,log,ids),
      ('dropped input token',echo,request,raw,log,ids[:-1]),
      ('missing log evidence',echo,request,raw,b'',ids),
      ('public boundary on capacity turn',echo,request,dict(raw,content=raw['content']+'</think>'),log,ids),
      ('fake stop type',echo,request,dict(raw,stop_type='eos'),log,ids),
      ('missing generated id',echo,request,dict(raw,tokens=raw['tokens'][:-1]),log,ids),
      ('wrong server generated id',echo,request,dict(raw,tokens=raw['tokens'][:-1]+[12194]),log,ids),
      ('partial server prefill',echo,request,raw,log.replace(b'tokens: text = 16161, total = 16161',b'tokens: text = 15000, total = 15000'),ids),
      ('input cache reuse',echo,request,dict(raw,timings=dict(raw['timings'],cache_n=1)),log,ids),
      ('earlier truncation',echo,request,raw,log.replace(b'n_tokens = 16161, truncated = 0',b'n_tokens = 16161, truncated = 1'),ids),
      ('native decode position drift',echo,request,raw,log.replace(b'n_tokens = 16161, truncated = 0',b'n_tokens = 16160, truncated = 0'),ids),
      ('context shift logged',echo,request,raw,log+b'\n01.02.003.004 D slot process_toke: id  0 | task 13576 | slot context shift,\n',ids)]
    for label,x,y,z,logs,w in cases:
        negative(label,lambda:prove(x,y,z,s,logs,w))
        negative('producer: '+label,lambda:capacity_recording.prove(x,y,z,schemas,s,logs,tokenize=lambda *unused:(w,raw['content'].encode())))
    eqfile=HERE.parent/'equivalence.json';claimed=d.read(eqfile)
    assert claimed['source_sha256']==d.sha(HERE.parent/'capacity_recording.py') and claimed['vocabulary_source_sha256']==d.sha(capacity_recording.VOCAB_SOURCE)
    assert same(claimed['incident']['terminal'],dict(calls=[],final=None,error=ERROR,tokens_by_stage=[len(raw['tokens'])]))
    assert all(claimed['incident']['proof'][k]==v for k,v in original.items()) and len(set(claimed['incident']['failed_closed']))==20
    normal=historical_calls()
    assert all(claimed['ordinary'][k]==dict(cases=12,unchanged_model_generations=v,identical_requests=2*v,ordinary_errors=0) for k,v in normal.items())
    rehearsal=terminal_fixture(ep,raw,original,log)
    assert normal=={'gate1':45,'gate3':27}
    return dict(accepted=True,reviewer=d.REVIEWER,scope='recording_only_output_context_limit',recorder_sha256=d.sha(HERE.parent/'capacity_recording.py'),
                vocabulary_source_sha256=d.sha(capacity_recording.VOCAB_SOURCE),historical_gate_sha256={s:d.sha(ROOT/s/'outcomes.json') for s in normal},
                equivalence_sha256=d.sha(eqfile),table_equivalence_sha256=d.sha(ROOT/'gate2-v2/equivalence-review.json'),incident_seal_sha256=d.sha(INCIDENT/'seal.json'),
                independent_native_incident_review=d.sha(DEVREVIEW),original_case=original,identical_normal_turns=normal,
                negative_controls=negatives,independent_tokenizer=vocab,prospective_terminal_rehearsal=rehearsal)

def reconstruct(ep,block,row,template,grammar,historical):
    from capacity_episode import episode
    capacity=list(ep.glob('capacity-proof-*.json'))
    flags=[i for i,_ in enumerate(sorted(ep.glob('turn-*.json'))) if d.read(ep/f'wire-{i*2+1:03d}-response.json')['truncated']]
    if not flags:
        assert not capacity
        return ordinary_scores.reconstruct(ep,block,row,template,grammar,historical)
    assert flags==[len(list(ep.glob('turn-*.json')))-1] and len(capacity)==1
    with patch.object(ordinary_scores,'episode',episode):
        return ordinary_scores.reconstruct(ep,block,row,template,grammar,historical)

if __name__=='__main__':print(json.dumps(qualification(),indent=2,allow_nan=False))
