"""Static setup validation and local prefix-only preservation probes; no remote actions."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

script=Path(__file__).resolve().parents[1]/'controller/prepare_remote.sh'
source=script.read_text()
subprocess.run(['bash','-n',str(script)],check=True)
blocks=re.findall(r"<<'PY'\n(.*?)\nPY\n",source,re.S)
assert len(blocks)==2
for i,block in enumerate(blocks):compile(block,'setup-inline-'+str(i),'exec')
assert 'test "$(cat "$E/vocabulary-check.txt")" = 151667' in source
prefix=source.split('date -u',1)[0]
results=[]
for existing in ['setup.log','setup.status']:
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);(root/'evidence').mkdir()
        sentinel=root/'evidence'/existing;sentinel.write_bytes(b'previous-attempt-evidence\n')
        probe=prefix.replace('cd "$HOME/cloud32b"','cd '+shlex.quote(td))
        result=subprocess.run(['bash','-c',probe],capture_output=True)
        assert result.returncode!=0
        assert sentinel.read_bytes()==b'previous-attempt-evidence\n'
        results.append({'existing':existing,'rejected':True,'original_bytes_preserved':True})
print(json.dumps({'setup_sha256':sha256(script.read_bytes()).hexdigest(),'shell_syntax_passed':True,'embedded_python_blocks_compiled':len(blocks),'preservation_probes':results,'vocabulary_control_id_assertion_present':True,'remote_actions':0,'model_generations':0},indent=2))
