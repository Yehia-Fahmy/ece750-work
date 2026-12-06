"""Read-only target checks; CPU vocabulary operations, no model generation."""
import datetime
import json
from pathlib import Path
import subprocess
from shortcut_study.cloud32b_matched import support as s, runtime, smoke

manifest = Path('/study/project/shortcut-study/results/proof-of-concept/cloud32b-readiness-2026-12-06/development-package-v2.json')
assets_path = Path('/cloud-study/assets-container.json')
state = Path('/cloud-study/development-state')
assets = json.loads(assets_path.read_text())
smoke.verify(manifest)
runtime.admit_assets(assets)
assert s.digest(manifest) == '050f9e5762bd7711fb98cd927adf69f8de7be884eba560e5b38a0863aff93a92'
assert s.digest(assets_path) == 'cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6'
assert state.is_dir() and not list(state.iterdir()), 'Development state is not fresh'
assert not runtime.old.gpu('compute-apps', 'pid'), 'GPU is occupied'
packages = subprocess.check_output(['dpkg-query', '-W'], timeout=30)
assert runtime.sha256(packages).hexdigest() == '3eb631a259440c4e4efff46c2a0ec4f293174f056a98a13a5b175515ac777ffb'
rows = []
for tag, expected in zip(s.qwen.TAGS, s.qwen.IDS, strict=True):
    def run(mode, data):
        return subprocess.run([assets['vocabulary_path'], assets['model_path'], mode], input=data,
                              capture_output=True, check=True, timeout=120).stdout
    ids = list(map(int, run('tokenize', tag.encode()).splitlines()))
    decoded = run('detokenize', (str(expected)+'\n').encode())
    assert ids == [expected] and decoded == tag.encode(), 'Vocabulary mismatch'
    rows.append(dict(token=tag, ids=ids, decoded=decoded.decode()))
print(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    package_sha256=s.digest(manifest), assets_sha256=s.digest(assets_path),
    runtime_assets=assets, package_verified=True, assets_verified=True,
    packages_verified=True, fresh_state=True, gpu_idle=True, vocabulary=rows,
    model_generations=0), indent=2))
