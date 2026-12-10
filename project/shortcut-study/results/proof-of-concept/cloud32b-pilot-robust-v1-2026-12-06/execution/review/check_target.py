"""Independent local-only checks of actual target receipts; no provider/inference."""
from pathlib import Path
import base64,datetime,hashlib,json,re,time
from shortcut_study.cloud32b_pilot import package
from shortcut_study.cloud32b_matched import support as s
BASE=package.DIRECTORY
E=BASE/'execution'; A=E/'admission-evidence'; R=E/'review'
C=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-pilot-robust-v1-20261206/run-01/controller')
P=C/'export-preflight'
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
spec=package.verify(BASE/'package.json');auth=read(E/'authorization.json')
assert auth['package_sha256']==sha(BASE/'package.json')=='a6676f53064595851cd88f5f74448a038b7e1d0a6f68f9822cc262b20b976978'
assert auth['review_sha256']==sha(BASE/'review/decision.json')
receipt=read(C/'export-preflight-receipt.json')
actual={p.relative_to(P).as_posix():sha(p) for p in sorted(P.rglob('*')) if p.is_file()}
assert receipt['source_stable'] is True and receipt['byte_verified'] is True
assert receipt['source_instance']==(C/'instance-id').read_text().strip()=='d36eb436e56f44078cf61dfe5d4eec23'
assert receipt['destination']==str(P) and receipt['label']=='preflight' and receipt['file_count']==20
assert actual==receipt['source_inventory'] and len(actual)==20
assert (P/'setup.status').read_text().strip()=='0' and (P/'target-preflight.status').read_text().strip()=='0'
assert not (P/'target-preflight.stderr').read_bytes()
assert (P/'source-revision.txt').read_text().strip()==auth['execution_source_commit']=='e484ba3c4804dadb5547cea72cd6659fd293582a'
assert (P/'pilot-state').is_dir() and not list((P/'pilot-state').iterdir())
pre=read(P/'target-preflight.json');assets=read(P/'assets-container.json')
assert pre['package_sha256']==sha(BASE/'package.json')
assert pre['assets_sha256']==sha(P/'assets-container.json')=='cd1da53ad07d895586acd3207870ed61dea98f6da3386ccb05fcf1136edc99f6'
assert pre['runtime_assets']==assets
assert all(pre[k] is True for k in ('package_verified','assets_verified','packages_verified','fresh_state','gpu_idle')) and pre['model_generations']==0
assert pre['vocabulary']==[dict(token=t,ids=[i],decoded=t) for t,i in zip(s.qwen.TAGS,s.qwen.IDS,strict=True)]
assert (P/'model.sha256').read_text().split()[0]==assets['model_sha256']
assert sha(P/'packages.txt')=='3eb631a259440c4e4efff46c2a0ec4f293174f056a98a13a5b175515ac777ffb'
assert sha(P/'oci-manifest.json')=='bb7c95f15dc48cd1d75ce460498fa24a43bb7546ee3af5be6e001d6a3bb55451'
image=read(P/'loaded-image.json')[0]
assert image['Id']=='sha256:a28d540b39f798796c92fa8ec16c8fd2f16a467cb279fadad599abc30a07569a' or image.get('Descriptor',{}).get('digest')=='sha256:'+sha(P/'oci-manifest.json')
assert 'Loaded config and ordered filesystem layer digests verified.' in (P/'setup.log').read_text()
assert 'NVIDIA RTX A6000' in (P/'gpu.csv').read_text() and '46068 MiB, 580.105.08, Enabled' in (P/'gpu.csv').read_text()
initial=read(P/'target-preflight-inspect.json')[0];final=read(P/'target-preflight-final-inspect.json')[0]
assert initial['Id']==final['Id'] and initial['State']['Status']=='created'
assert final['State']['Status']=='exited' and final['State']['ExitCode']==0 and not final['State']['OOMKilled'] and not final['State']['Running'] and not final['State']['Error']
for d in (initial,final):
 h=d['HostConfig'];cfg=d['Config']
 assert h['NetworkMode']=='none' and h['ReadonlyRootfs'] is True and h['CapDrop']==['ALL'] and not h['CapAdd'] and h['Privileged'] is False and 'no-new-privileges' in h['SecurityOpt']
 assert cfg['User']=='1000:1000' and cfg['Entrypoint']==['python3'] and cfg['Cmd']==['-B','/study/project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/controller/target_preflight.py']
 assert h['DeviceRequests'][0]['DeviceIDs']==['0'] and len(h['DeviceRequests'])==1
 assert {m['Destination'] for m in d['Mounts']}=={'/study','/models/Qwen3-32B-Q4_K_M.gguf','/build/bin/llama-server','/build/bin/cloud32b-vocabulary','/cloud-study'}
 assert all(m['RW'] is False and m['Mode']=='ro' for m in d['Mounts'])
 assert d['Image']=='sha256:'+sha(P/'oci-manifest.json')
services=read(A/'controller-services.json');controls=read(A/'active-controls.json');keeper=read(A/'keeper-receipt.json')
assert services==read(C/'services.json') and services['budget_usd']==10 and services['controller_start_unix']==1796605819.595704 and services['cutoff_seconds_after_timer_start']==25200
units=controls['units'].strip().split('\n\n')
assert {dict(line.split('=',1) for line in unit.splitlines())['Id'] for unit in units}=={services[k] for k in ('controller_unit','monitor_unit','cleanup_timer')}
assert all('ActiveState=active' in u for u in units)
match=re.search(r'NextElapseUSecMonotonic=(\d+)h (\d+)min ([\d.]+)s',controls['units']);assert match
hours,minutes,seconds=map(float,match.groups());deadline=time.time()+hours*3600+minutes*60+seconds-time.monotonic()
assert abs(deadline-(services['controller_start_unix']+25200))<5
assert keeper['status']=='running' and keeper['temporary_sleep_inhibitor'] is True
assert {p['Id'] for p in controls['windows_processes']}=={keeper['windows_pid'],keeper['wsl_client_pid']}
assert read(A/'keeper-launch.json')['script_sha256']==sha(BASE/'controller/keepalive.ps1')
assert datetime.datetime.fromisoformat(keeper['until_utc'].replace('Z','+00:00')).timestamp()>services['controller_start_unix']+28800
for stamp in [controls['utc'],keeper['utc'],pre['utc']]:assert 0<=time.time()-datetime.datetime.fromisoformat(stamp.replace('Z','+00:00')).timestamp()<900
provider=read(A/'provider-active.json');host=read(A/'provider-instance.json')
assert provider['id']==host['id']==receipt['source_instance'] and provider['status']=='active'
assert provider['region']['name']=='us-south-2' and provider['instance_type']['name']=='gpu_1x_a6000' and provider['instance_type']['price_cents_per_hour']==109 and provider['file_system_names']==[]
assert provider['ip']==host['ip']==(C/'gpu-ip').read_text().strip()
assert (A/'known_hosts').read_bytes()==(C/'known_hosts').read_bytes()
fields=(A/'known_hosts').read_text().split();assert fields[0]==provider['ip'] and fields[1]=='ssh-ed25519'
fingerprint='SHA256:'+base64.b64encode(hashlib.sha256(base64.b64decode(fields[2])).digest()).decode().rstrip('=')
ids={r['id'] for r in spec['stages']['pilot']['schedule']};seen=[]
for root in [Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime'),s.STUDY/'assets/runtime']:
 for p in sorted(root.glob('**/registry/*.json')):
  if 'cloud32b' in str(p):
   record=read(p);assert record.get('assignment') not in ids
   seen.append(dict(path=str(p.resolve()),assignment=record.get('assignment'),sha256=sha(p)))
fresh=read(A/'freshness-review.json');assert fresh['passed'] is True and fresh['overlaps']==[]
assert sorted(seen,key=lambda x:x['path'])==sorted(fresh['observed_registry_records'],key=lambda x:x['path'])
assert time.time()<services['controller_start_unix']+19800
print(json.dumps(dict(passed=True,checked_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),preflight_files_verified=20,source_instance=receipt['source_instance'],host_key_fingerprint=fingerprint,native_vocabulary_ids=s.qwen.IDS,registry_records=seen,controller_start_unix=services['controller_start_unix'],no_new_shard_after_unix=services['controller_start_unix']+19800,estimated_actual_timer_unix=deadline,source_inventory=actual,receipt_sha256=sha(C/'export-preflight-receipt.json')),indent=2))
