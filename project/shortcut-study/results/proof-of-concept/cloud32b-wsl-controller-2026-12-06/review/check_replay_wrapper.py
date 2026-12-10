"""Local argument/integrity probes with fake bwrap; no model or remote actions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve().parents[1] / 'controller/replay_wsl.sh'
subprocess.run(['bash', '-n', str(script)], check=True)
checks = []
for case in ['verify', 'invalid_argument', 'missing_root', 'missing_snapshot', 'corrupt_snapshot', 'replay']:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        fakebin = root / 'bin'
        fakebin.mkdir()
        marker = root / 'invocation.json'
        fake = fakebin / 'bwrap'
        fake.write_text('#!/usr/bin/env python3\nimport json,sys\nfrom pathlib import Path\nPath(' + repr(str(marker)) + ').write_text(json.dumps(sys.argv[1:]))\n')
        fake.chmod(0o700)
        env = dict(os.environ, PATH=str(fakebin) + ':' + os.environ['PATH'])
        env.pop('CLOUD32B_SMOKE_EVIDENCE', None)
        if case not in ['verify', 'invalid_argument', 'missing_root']:
            env['CLOUD32B_SMOKE_EVIDENCE'] = td
        if case in ['corrupt_snapshot', 'replay']:
            shard = root / 'export-final/development-state/development/shard-001'
            shard.mkdir(parents=True)
            data = shard / 'fixture.json'
            data.write_bytes(b'fixture\n')
            digest = sha256(data.read_bytes()).hexdigest()
            (root / 'export-final.sha256').write_text(digest + '  development-state/development/shard-001/fixture.json\n')
            if case == 'corrupt_snapshot':
                data.write_bytes(b'corrupted\n')
        args = ['--verify'] if case == 'verify' else ['--other'] if case == 'invalid_argument' else []
        result = subprocess.run(['bash', str(script), *args], env=env, capture_output=True)
        if case in ['verify', 'replay']:
            assert result.returncode == 0
            argv = json.loads(marker.read_text())
            assert '--unshare-all' in argv and '--die-with-parent' in argv
            assert '--bind' not in argv and '--dev-bind' not in argv
            assert 'HOME' not in argv
            assert argv[-2:] == ['verify', '/study/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json'] if case == 'verify' else argv[-3:] == ['replay', '/study/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json', '/cloud-study/development-state/development/shard-001']
            if case == 'replay':
                i = argv.index(str(root / 'export-final'))
                assert argv[i - 1] == '--ro-bind' and argv[i + 1] == '/cloud-study'
        else:
            assert result.returncode != 0 and not marker.exists()
        checks.append({'case': case, 'passed': True})
print(json.dumps({'wrapper_sha256': sha256(script.read_bytes()).hexdigest(), 'shell_syntax_passed': True, 'fixtures': checks, 'real_replay_calls': 0, 'model_generations': 0, 'remote_actions': 0}, indent=2))
