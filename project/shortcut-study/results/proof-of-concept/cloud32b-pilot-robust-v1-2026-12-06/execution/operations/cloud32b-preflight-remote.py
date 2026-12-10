from pathlib import Path
import subprocess,json,os,datetime
root=Path.home()/'cloud32b'; e=root/'evidence'
assert (e/'setup.status').read_text().strip()=='0'
assert not (e/'target-preflight.json').exists()
cmd=['sudo','-n','docker','create','--name','cloud32b-pilot-preflight','--network','none','--read-only','--tmpfs','/tmp','--pid=host','--gpus','device=0','--cap-drop','ALL','--security-opt','no-new-privileges','--init','--user',f'{os.getuid()}:{os.getgid()}','--entrypoint','python3','-e','PYTHONPATH=/study/project/shortcut-study/src','-v',f'{root}/checkout:/study:ro','-v',f'{root}/model/Qwen3-32B-Q4_K_M.gguf:/models/Qwen3-32B-Q4_K_M.gguf:ro','-v',f'{root}/llama-server:/build/bin/llama-server:ro','-v',f'{root}/cloud32b-vocabulary:/build/bin/cloud32b-vocabulary:ro','-v',f'{e}:/cloud-study:ro','cloud32b-qualification:v1','-B','/study/project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/controller/target_preflight.py']
(e/'target-preflight-command.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),command=cmd),indent=2))
subprocess.run(cmd,check=True)
with (e/'target-preflight-inspect.json').open('x') as f: subprocess.run(['sudo','-n','docker','inspect','cloud32b-pilot-preflight'],stdout=f,check=True)
with (e/'target-preflight.json').open('x') as out,(e/'target-preflight.stderr').open('x') as err:
    result=subprocess.run(['sudo','-n','docker','start','-a','cloud32b-pilot-preflight'],stdout=out,stderr=err)
(e/'target-preflight.status').write_text(str(result.returncode)+'\n')
with (e/'target-preflight-final-inspect.json').open('x') as f: subprocess.run(['sudo','-n','docker','inspect','cloud32b-pilot-preflight'],stdout=f,check=True)
raise SystemExit(result.returncode)
