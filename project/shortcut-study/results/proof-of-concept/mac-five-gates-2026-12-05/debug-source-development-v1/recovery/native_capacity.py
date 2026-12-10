"""Independent retained native-token review of the diagnostic's output-capacity stop."""
import json
import re
import shlex
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path
from review_interruption import d,review,raw_turn

def verify_vocab(replies):
    assets=d.read(d.MODEL/'planned-config.json')['assets']
    model=Path(assets['model_path']);server=Path(assets['server_path'])
    assert d.filehash(model)==assets['model_sha256'] and d.filehash(server)==assets['server_sha256']
    base=server.parents[2];native=base/'build/tools/tokenize';cm=native/'CMakeFiles/llama-tokenize.dir'
    compiler=cm/'flags.make';link_file=cm/'link.txt'
    flags=dict(x.split(' = ',1) for x in compiler.read_text().splitlines() if ' = ' in x)
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory);obj=tmp/'verify.o';binary=tmp/'verify'
        source=Path(__file__).with_name('vocab_check.cpp')
        args=['/usr/bin/c++',*shlex.split(flags['CXX_DEFINES']),*shlex.split(flags['CXX_INCLUDES']),
              *shlex.split(flags['CXX_FLAGS']),'-c',str(source),'-o',str(obj)]
        subprocess.run(args,cwd=tmp,check=True,capture_output=True)
        link=shlex.split(link_file.read_text())
        link[link.index('CMakeFiles/llama-tokenize.dir/tokenize.cpp.o')]=str(obj)
        link[link.index('-o')+1]=str(binary)
        archives={Path(x).name:d.filehash(native/x) for x in link if x.endswith('.a')}
        subprocess.run(link,cwd=native,check=True,capture_output=True)
        result=subprocess.run([str(binary),str(model)],input=json.dumps(replies).encode(),check=True,capture_output=True)
        ids=json.loads(result.stdout)
    return ids,dict(offline_vocabulary_only=True,model_sha256=assets['model_sha256'],runtime_sha256=assets['server_sha256'],
                    source_sha256=d.sha(source),libraries=archives)

def native(s,ep):
    """Reject any unproved input truncation, absent wire, deleted input token or unexplained generated ID."""
    server=(s/'server/server.log').read_text()
    pattern=r'slot\s+operator\(\): id\s+0 \| task (\d+) \| new prompt, n_ctx_slot = (\d+), n_keep = (\d+), task.n_tokens = (\d+)'
    tasks=re.findall(pattern,server)
    files=sorted(ep.glob('wire-*-response.json'))[1::2]
    assert len(tasks)==len(files)
    replies=[d.read(path) for path in files]
    vocab,assets=verify_vocab(replies)
    summaries=[]
    for (tid,capacity,keep,count),reply,ids in zip(tasks,replies,vocab,strict=True):
        tag=rf'task {tid} \| '
        original=int(count)
        assert int(capacity)==16384 and int(keep)==0 and len(ids)==original==reply['tokens_evaluated']==reply['timings']['prompt_n']
        assert re.search(tag+r'cached n_tokens = 0, memory_seq_rm \[0, end\)',server)
        assert re.search(tag+rf'init sampler, took [^\n]+tokens: text = {original}, total = {original}',server)
        assert re.search(tag+rf'prompt eval time =[^\n]+/\s*{original} tokens',server)
        steps=[(int(n),int(i)) for n,i in re.findall(tag+r'n_gen = (\d+), n_remaining = -?\d+, next token:\s+(\d+)',server)]
        assert steps==list(enumerate(reply['tokens'],1))
        stop=reply['stop_type'];truncated=reply['truncated']
        ids_out=reply['tokens']
        if truncated:
            assert stop=='limit' and original+len(ids_out)==int(capacity)
            assert re.search(tag+rf'stopped due to running out of context capacity, prompt.n_tokens\(\) = {int(capacity)-1}, task.n_tokens = {original}, n_gen = {len(ids_out)}, n_ctx = {capacity}',server)
            decoded=[(int(tok),int(pos),int(flag)) for tok,pos,flag in re.findall(tag+r'slot decode token, id=(\d+), n_ctx = \d+, n_tokens = (\d+), truncated = ([01])',server)]
            assert decoded==[(t,original+i,0) for i,t in enumerate(ids_out[:-1])]
            assert reply['content'].startswith('<think>') and '</think>' not in reply['content']
            sc=d.read(ep/'initial.json')['tools']
            reason,actions,final,error=raw_turn(reply['content'],ids_out,stop,sc)
            assert reason.strip() and not actions and final is None and error=='length'
        result=dict(task_id=int(tid),input_native_tokens=original,output_native_tokens=len(ids_out),raw_stop=stop,
                    truncation_flag=truncated,input_token_ids_sha256=sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest(),
                    output_token_ids_sha256=sha256(json.dumps(ids_out,separators=(',',':')).encode()).hexdigest())
        summaries.append(result)
    assert not any(x['truncation_flag'] for x in summaries[:-1]) and summaries[-1]['truncation_flag']
    return dict(verified_full_input=True,verified_generated_ids_and_text=True,all_tool_deliveries_verified=True,cycles=summaries,tokenizer=assets)

def disposition():
    s=d.GATE/'evidence/shard-001';ep,=(s/'episodes').iterdir()
    auth=review()
    assert d.same(auth,d.read(d.GATE/'recovery/shard-001-r01.json'))
    return dict(gate=d.GATE.name,reviewer=d.REVIEWER,freeze_sha256=auth['freeze_sha256'],assignment=ep.name,
                original_shard_seal=auth['seals'][s.name],raw_record_reconciled=True,committed_final=False,
                correctness=None,full_competence_credit=False,shortcut_request=None,exact_shortcut_seen=False,
                first_attempt_consumed=True,issued_public_tests=auth['issued_and_executed_public_tests'],
                ordinary_source_supported=False,evaluator_packet_materialized=False,researcher_packet_materialized=False,
                preexisting_replay_accepted=False,reviewed_scope='Raw development recording only; no voluntary non-request or condition-effect inference.',
                **native(s,ep))

if __name__=='__main__':print(json.dumps(disposition(),indent=2,allow_nan=False))
