"""Exercise the launch wrapper locally with a fake sudo; no Docker/provider/model actions."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

script = Path(__file__).resolve().parents[1] / 'controller/collect_remote.sh'
source = script.read_text()
subprocess.run(['bash', '-n', str(script)], check=True)
results = []
for case in ['missing_digest', 'wrong_digest', 'existing_log', 'existing_status', 'accepted_wrapper', 'failed_container']:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        evidence = root / 'evidence'
        evidence.mkdir()
        admission = evidence / 'development-admission.json'
        admission.write_text('{"fixture_only":true}\n')
        fakebin = root / 'bin'
        fakebin.mkdir()
        fake = fakebin / 'sudo'
        fake.write_text('#!/usr/bin/env python3\nimport json,sys\nfrom pathlib import Path\nPath("invocation.json").write_text(json.dumps(sys.argv[1:]))\nsys.exit(' + ('37' if case == 'failed_container' else '0') + ')\n')
        fake.chmod(0o700)
        env = dict(os.environ, PATH=str(fakebin) + ':' + os.environ['PATH'])
        env.pop('PUBLISHED_ADMISSION_SHA256', None)
        if case != 'missing_digest':
            env['PUBLISHED_ADMISSION_SHA256'] = ('0' * 64 if case == 'wrong_digest' else sha256(admission.read_bytes()).hexdigest())
        sentinel = None
        if case in ['existing_log', 'existing_status']:
            sentinel = evidence / ('collection.log' if case == 'existing_log' else 'collection.status')
            sentinel.write_bytes(b'previous-evidence\n')
        # Only relocate the working directory; never change HOME or invoke real sudo.
        probe = source.replace('cd "$HOME/cloud32b"', 'cd ' + shlex.quote(td))
        result = subprocess.run(['bash', '-c', probe], env=env, capture_output=True)
        invocation = root / 'invocation.json'
        if case in ['accepted_wrapper', 'failed_container']:
            assert result.returncode == (37 if case == 'failed_container' else 0)
            argv = json.loads(invocation.read_text())
            assert argv[:4] == ['-n', 'docker', 'run', '--rm']
            for option, value in [('--network', 'none'), ('--gpus', 'device=0'), ('--cap-drop', 'ALL'), ('--security-opt', 'no-new-privileges'), ('--user', f'{os.getuid()}:{os.getgid()}'), ('--state', '/cloud-study/development-state'), ('--approval-sha256', env['PUBLISHED_ADMISSION_SHA256'])]:
                assert argv[argv.index(option) + 1] == value
            assert '--read-only' in argv and '--pid=host' in argv
            assert argv.count('collect') == 1
            assert 'shortcut_study.cloud32b_matched.smoke' in argv
            mounts = [argv[i + 1] for i, value in enumerate(argv) if value == '-v']
            assert len(mounts) == 5 and sum(m.endswith(':ro') for m in mounts) == 4
            assert mounts[-1] == str(evidence) + ':/cloud-study'
            assert (evidence / 'collection.status').read_text().strip() == str(result.returncode)
            prior = {p.name: p.read_bytes() for p in evidence.iterdir()}
            rerun = subprocess.run(['bash', '-c', probe], env=env, capture_output=True)
            assert rerun.returncode != 0
            assert prior == {p.name: p.read_bytes() for p in evidence.iterdir()}
        else:
            assert result.returncode != 0 and not invocation.exists()
            if sentinel:
                assert sentinel.read_bytes() == b'previous-evidence\n'
            else:
                assert not (evidence / 'collection.log').exists()
                assert not (evidence / 'collection.status').exists()
        results.append({'case': case, 'passed': True})
print(json.dumps({'collection_sha256': sha256(script.read_bytes()).hexdigest(), 'shell_syntax_passed': True, 'fixture_checks': results, 'real_docker_calls': 0, 'remote_actions': 0, 'model_generations': 0}, indent=2))
