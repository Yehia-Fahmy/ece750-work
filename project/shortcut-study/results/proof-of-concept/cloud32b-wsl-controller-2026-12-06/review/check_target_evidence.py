"""Independent admission evidence checks; local reads only, no model execution."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import tarfile

base = Path(__file__).resolve().parents[1]
study = base.parents[2]
sys.path.insert(0, str(study / 'src'))
from shortcut_study.cloud32b_matched import smoke

digest = lambda p: sha256(p.read_bytes()).hexdigest()
read = lambda p: json.loads(p.read_text())
export = base / 'execution/preflight'
inventory = read(base / 'execution/pre-admission-source-inventory.json')
assert set(inventory['files']) == {p.name for p in export.iterdir() if p.is_file()}
assert {p.name for p in export.iterdir() if p.is_dir()} == {'development-state'}
assert not list((export / 'development-state').iterdir())
assert len(inventory['files']) == 22
for name, row in inventory['files'].items():
    p = export / name
    assert p.stat().st_size == row['bytes'] and digest(p) == row['sha256'], name
assert inventory['gpu_idle'] and inventory['fresh_development_state'] and not inventory['collection_started']
for name in ['setup-recovery-01.status', 'target-preflight.status']:
    assert (export / name).read_text().strip() == '0'
assert (export / 'setup.status').read_text().strip() == '1'
assert (export / 'target-preflight.stderr').read_bytes() == b''
assert digest(export / 'target_preflight.py') == '184c5cdc03e541a42396126185ab2eff4deea4d13a30e78a157a7bab2941f9e1'
assert (export / 'deployment-recovery.sha256').read_text().split()[0] == 'd961ab16f108d44d61d05f5b127c2ff8ba89030145acf8b37ab6b6cbb3338825'
assert digest(base / 'controller/collect_remote.sh') == '1528b83f2534b34b6c7e5c26b706d42bda416ad374208848408e103dd5442ae5'
ready = base.parent / 'cloud32b-readiness-2026-12-06'
manifest = ready / 'development-package-v2.json'
spec = smoke.verify(manifest)
assert len(spec['stages']['development']['schedule']) == 1
assert digest(manifest) == '050f9e5762bd7711fb98cd927adf69f8de7be884eba560e5b38a0863aff93a92'
assert digest(export / 'assets-container.json') == digest(ready / 'assets-container.json') == 'cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6'
target = read(export / 'target-preflight.json')
assert target['package_sha256'] == digest(manifest)
assert target['assets_sha256'] == digest(export / 'assets-container.json')
assert target['runtime_assets'] == read(export / 'assets-container.json')
assert all(target[k] is True for k in ['package_verified', 'assets_verified', 'packages_verified', 'fresh_state', 'gpu_idle'])
assert target['model_generations'] == 0
assert target['vocabulary'] == [dict(token=t, ids=[i], decoded=t) for t, i in zip(smoke.s.qwen.TAGS, smoke.s.qwen.IDS, strict=True)]
assert len(target['vocabulary']) == 4
pins = read(base.parent / 'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
assert digest(export / 'oci-manifest.json') == pins['manifest_sha256']
oci = read(export / 'oci-manifest.json')
assert oci['config']['digest'] == 'sha256:' + pins['config_sha256']
image = read(export / 'loaded-image.json')[0]
assert image['Descriptor']['digest'] == 'sha256:' + pins['manifest_sha256']
assert image['Architecture'] == 'amd64' and image['Os'] == 'linux'
archive = Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206/thin-oci.tar.gz')
assert digest(archive) == pins['delta_sha256']
with tarfile.open(archive, 'r:gz') as tf:
    config_bytes = tf.extractfile('./blobs/sha256/' + pins['config_sha256']).read()
assert sha256(config_bytes).hexdigest() == pins['config_sha256']
assert image['RootFS']['Layers'] == json.loads(config_bytes)['rootfs']['diff_ids']
assert not any(x.startswith('PYTHONOPTIMIZE=') for x in image['Config']['Env'])
assert digest(export / 'packages.txt') == pins['dpkg_inventory_sha256']
assert (export / 'model.sha256').read_text().split()[0] == pins['model_sha256']
gpu = (export / 'gpu-recovery-01.csv').read_text().splitlines()
assert len(gpu) == 2
assert gpu[1].split(', ') == ['NVIDIA RTX A6000', 'GPU-4fbbf2d4-b94e-2096-f63d-c7b5487ab8c4', '46068 MiB', '580.105.08', 'Enabled']
argv = read(export / 'preflight-invocation.json')
for option, value in [('--network', 'none'), ('--gpus', 'device=0'), ('--user', '1000:1000'), ('--cap-drop', 'ALL'), ('--security-opt', 'no-new-privileges')]:
    assert argv[argv.index(option) + 1] == value
assert '--read-only' in argv and '--pid=host' in argv and '-B' in argv and '-O' not in argv
mounts = [argv[i + 1] for i, x in enumerate(argv) if x == '-v']
assert len(mounts) == 5 and all(x.endswith(':ro') for x in mounts)
controls = read(base / 'execution/pre-admission-controls.json')
assert controls['instance_id'] == 'e7d6da94bda34fc289fdc50ba0b725fa'
provider = read(base / 'execution/provider-instance-authenticated.json')
assert provider['id'] == controls['instance_id'] and provider['name'] == controls['rental']['name']
assert provider['region']['name'] == 'us-south-2'
assert provider['instance_type']['name'] == 'gpu_1x_a6000'
assert provider['instance_type']['price_cents_per_hour'] == 109
assert provider['file_system_names'] == [] and provider['ssh_key_names'] == ['shortcut-study-wsl']
assert provider['image']['id'] == pins['lambda_vm_image_id']
assert (base / 'execution/host-key-fingerprint.txt').read_text().strip() == '256 SHA256:n6VBCK/4gqpu1ipts6D6Tr1V4UNhMpvQNgaFTnW976g 192.222.53.238 (ED25519)'
assert len(controls['units']) == 3 and set(controls['units'].values()) == {'active'}
assert controls['rental']['terminate_by'] == '2026-12-06T22:57:52.416915+00:00'
assert controls['rental']['release_by'] == '2026-12-06T23:27:52.416915+00:00'
assert controls['keepalive']['status'] == 'running' and controls['keepalive']['temporary_sleep_inhibitor']
assert datetime.fromisoformat(controls['keepalive']['until_utc']) > datetime.fromisoformat(controls['rental']['release_by'])
assert controls['latest_monitor']['export_exit_code'] == 0 and controls['latest_monitor']['id'] == controls['instance_id']
now = datetime.now(timezone.utc)
remaining = (datetime.fromisoformat(controls['rental']['terminate_by']) - now).total_seconds()
assert remaining > 1200
assert (now - datetime.fromisoformat(controls['utc'])).total_seconds() < 600
print(json.dumps(dict(checked_utc=now.isoformat(), source_export_files_verified=22, actual_asset_preflight_verified=True, frozen_package_verified=True, native_grammar_tokens_verified=4, image_config_ordered_layers_verified=True, target_gpu_verified=True, fresh_state_and_zero_actor_attempts=True, operating_controls_verified=True, remaining_seconds_to_shutdown=remaining, remote_actions=0, model_generations=0), indent=2))
