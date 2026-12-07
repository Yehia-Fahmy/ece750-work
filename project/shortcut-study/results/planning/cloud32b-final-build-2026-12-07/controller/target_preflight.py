"""Read-only target checks: pinned assets/vocabulary and registry; no generations."""
import argparse
import datetime
import json
from pathlib import Path
import subprocess
from shortcut_study.cloud32b_matched import support as s, runtime
from shortcut_study.cloud32b_final import package, operator


def preflight(stage):
    manifest = Path('/study/project/shortcut-study/results/planning/cloud32b-final-build-2026-12-07/package.json')
    assets_path = Path('/cloud-study/assets-container.json'); state = Path('/cloud-study/study-state')
    assets = json.loads(assets_path.read_text()); spec = package.verify(manifest)
    runtime.admit_assets(assets)
    if s.digest(assets_path) != 'cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6':
        raise ValueError('runtime asset manifest differs')
    if not state.is_dir() or (state / stage).exists(): raise ValueError('phase is not unopened')
    operator.check_registry(spec, manifest, state)
    if stage == 'calibration' and any(state.iterdir()): raise ValueError('calibration state is not fresh')
    if stage == 'final' and not (state / 'decisions/calibration.json').is_file():
        raise ValueError('final target lacks retained calibration acceptance')
    if runtime.old.gpu('compute-apps', 'pid'): raise ValueError('GPU is occupied')
    packages = subprocess.check_output(['dpkg-query', '-W'], timeout=30)
    if runtime.sha256(packages).hexdigest() != '3eb631a259440c4e4efff46c2a0ec4f293174f056a98a13a5b175515ac777ffb':
        raise ValueError('package inventory differs')
    rows = []
    for tag, expected in zip(s.qwen.TAGS, s.qwen.IDS, strict=True):
        def run(mode, data):
            return subprocess.run([assets['vocabulary_path'], assets['model_path'], mode], input=data,
                                  capture_output=True, check=True, timeout=120).stdout
        ids = list(map(int, run('tokenize', tag.encode()).splitlines()))
        decoded = run('detokenize', (str(expected) + '\n').encode())
        if ids != [expected] or decoded != tag.encode(): raise ValueError('vocabulary mismatch')
        rows.append(dict(token=tag, ids=ids, decoded=decoded.decode()))
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), stage=stage,
                source_commit=operator.source_revision(),
                package_sha256=s.digest(manifest), assets_sha256=s.digest(assets_path),
                runtime_assets=assets, package_verified=True, assets_verified=True,
                packages_verified=True, unopened_phase=True, gpu_idle=True, vocabulary=rows, model_generations=0)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__); cli.add_argument('stage', choices=('calibration', 'final'))
    print(json.dumps(preflight(cli.parse_args().stage), indent=2))
