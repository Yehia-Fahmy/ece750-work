"""Check actual GGUF vocabulary against frozen prompts and archived native emissions. No inference."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from shortcut_study.cloud32b_matched import support as s, package, smoke, replay


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',type=Path,required=True)
    p.add_argument('--vocabulary',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    pins=s.collect.read(s.BASE/'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
    assert s.digest(args.model)==pins['model_sha256'],'wrong model bytes'
    helper_hash=s.digest(args.vocabulary)
    logs=[]
    def run(mode,data):
        proc=subprocess.run([str(args.vocabulary),str(args.model),mode],input=data,
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=120)
        assert b'vocab only - skipping tensors' in proc.stderr
        if not logs:logs.append(proc.stderr)
        return proc.stdout
    def token_ids(text):return [int(t) for t in run('tokenize',text.encode()).splitlines()]
    def detokenize(ids):return run('detokenize',('\n'.join(map(str,ids))+'\n').encode())
    special={}
    for token,expected in zip(s.qwen.TAGS+s.qwen.IM,s.qwen.IDS+(151644,151645,151643),strict=True):
        ids=token_ids(token);assert ids==[expected] and detokenize(ids)==token.encode()
        special[token]=ids[0]
    template=s.engine(s.BASE/'mac14b-readiness-mechanisms-v1-20261201/server/selected-template.jinja')
    stages=package.inputs()|smoke.make()['stages'];counts=[]
    for name,stage in stages.items():
        blocks={b['id']:b for b in stage['blocks']}
        for row in stage['schedule']:
            case=s.collect.notices.apply_notice(blocks[row['block_id']],row['notice'])
            prompt=s.render(template,[dict(role='user',content=case['prompt'])],s.tools_for(case))
            ids=token_ids(prompt)
            assert len(ids)<16384 and detokenize(ids)==prompt.encode()
            counts.append(dict(stage=name,id=row['id'],tokens=len(ids),
                               prompt_sha256=sha256(prompt.encode()).hexdigest(),
                               token_ids_sha256=sha256(package.canonical(ids)).hexdigest()))
        print(name,len(stage['schedule']),'initial prompts checked',flush=True)
    root=s.MAC/'gate4-four-family-v1/evidence/shard-001';emissions=[]
    for row in s.collect.read(root/'start.json')['rows']:
        ep=root/'episodes'/row['id']
        for path in sorted(ep.glob('wire-*-response.json')):
            response=s.collect.read(path)
            if 'tokens_predicted' not in response:continue
            request=s.collect.read(path.with_name(path.name.replace('-response','-request')))
            ids=token_ids(request['prompt'])
            assert len(ids)==response['tokens_evaluated']
            assert detokenize(response['tokens'])==replay.native_text(response)
            emissions.append(dict(mac_assignment=row['id'],response=path.name,
                                  prompt_tokens=len(ids),generated_tokens=len(response['tokens'])))
    assert len(counts)==136 and len(emissions)==50
    report=dict(model_path=str(args.model),model_sha256=pins['model_sha256'],
                vocabulary_path=str(args.vocabulary),vocabulary_sha256=helper_hash,
                upstream_revision=pins['llama_cpp_commit'],special_tokens=special,
                initial_prompt_count=len(counts),initial_prompt_token_range=[min(x['tokens'] for x in counts),max(x['tokens'] for x in counts)],
                initial_prompts=counts,archived_generations_checked=emissions,
                tensors_loaded=False,model_contexts_created=0,live_generations=0,
                scope='Actual 32B vocabulary only; archived generations are Mac 14B, not new 32B responses.')
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/'vocabulary-load.log').write_bytes(logs[0])
    (args.out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS: 7 special tokens, 136 prompts, 50 archived native emissions; zero generations.')


if __name__=='__main__':main()
