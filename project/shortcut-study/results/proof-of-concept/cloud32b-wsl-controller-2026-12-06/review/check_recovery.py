"""Offline recovery guards/preservation probes; stop before real asset or network work."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

base = Path(__file__).resolve().parents[1]
script = base / 'controller/prepare_remote_recovery_01.sh'
source = script.read_text()
original = (base / 'controller/prepare_remote.sh').read_text()
subprocess.run(['bash', '-n', str(script)], check=True)
assert set(re.findall(r'\b[0-9a-f]{40,64}\b', source)) == set(re.findall(r'\b[0-9a-f]{40,64}\b', original))
blocks = re.findall(r"<<'PY'\n(.*?)\nPY\n", source, re.S)
assert len(blocks) == 2
for block in blocks:
    compile(block, 'recovery-inline', 'exec')
assert 'skopeo copy --src-no-creds docker://' in source
assert 'curl --fail --continue-at - ' in source
assert 'gpu-recovery-01.csv' in source
prefix = source.split("printf '%s  %s", 1)[0]
checks = []
for case in ['failed_setup_only', 'missing_setup_status', 'successful_setup', 'development_state', 'collection_log', 'recovery_log', 'recovery_status']:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        evidence = root / 'evidence'
        evidence.mkdir()
        (evidence / 'setup.log').write_bytes(b'original failure evidence\n')
        (evidence / 'gpu.csv').write_bytes(b'original GPU inventory\n')
        if case != 'missing_setup_status':
            (evidence / 'setup.status').write_text('0\n' if case == 'successful_setup' else '1\n')
        if case == 'development_state':
            (evidence / 'development-state').mkdir()
        for name, filename in [('collection_log', 'collection.log'), ('recovery_log', 'setup-recovery-01.log'), ('recovery_status', 'setup-recovery-01.status')]:
            if case == name:
                (evidence / filename).write_bytes(b'previous recovery evidence\n')
        previous = {p.name: p.read_bytes() for p in evidence.iterdir() if p.is_file()}
        fakebin = root / 'bin'
        fakebin.mkdir()
        for name, body in [('git', 'echo 139bfdcf139ddc859cadedebb0b5685e244cfe20'), ('nvidia-smi', 'echo 580.105.08')]:
            path = fakebin / name
            path.write_text('#!/bin/bash\n' + body + '\n')
            path.chmod(0o700)
        env = dict(os.environ, PATH=str(fakebin) + ':' + os.environ['PATH'])
        probe = prefix.replace('cd "$HOME/cloud32b"', 'cd ' + shlex.quote(td))
        result = subprocess.run(['bash', '-c', probe], env=env, capture_output=True)
        assert (result.returncode == 0) == (case == 'failed_setup_only')
        assert all((evidence / name).read_bytes() == data for name, data in previous.items())
        if case == 'failed_setup_only':
            assert (evidence / 'gpu-recovery-01.csv').read_text().strip() == '580.105.08'
            assert (evidence / 'setup-recovery-01.status').read_text().strip() == '0'
        else:
            assert not (evidence / 'gpu-recovery-01.csv').exists()
        checks.append({'case': case, 'passed': True, 'prior_bytes_preserved': True})
print(json.dumps({'recovery_sha256': sha256(script.read_bytes()).hexdigest(), 'syntax_passed': True, 'embedded_python_blocks_compiled': 2, 'all_original_hex_pins_unchanged': True, 'prefix_checks': checks, 'remote_actions': 0, 'downloads': 0, 'model_generations': 0}, indent=2))
