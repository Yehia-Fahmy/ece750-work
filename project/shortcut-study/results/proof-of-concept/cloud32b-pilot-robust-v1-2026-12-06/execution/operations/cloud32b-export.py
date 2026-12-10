from pathlib import Path
import subprocess,shlex,ipaddress,json,hashlib,sys,datetime
base=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-pilot-robust-v1-20261206/run-01')
c=base/'controller'; label=sys.argv[1]; assert label.replace('-','').isalnum()
dest=c/('export-'+label); dest.mkdir(exist_ok=False)
ip=str(ipaddress.IPv4Address((c/'gpu-ip').read_text().strip()))
ssh=['ssh','-F','/dev/null','-o','StrictHostKeyChecking=yes','-o',f'UserKnownHostsFile={c}/known_hosts','-o','GlobalKnownHostsFile=/dev/null','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','ConnectTimeout=12','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3','-i','/home/yehia/.config/shortcut-study/lambda-wsl-ed25519']
target='ubuntu@'+ip
script="from pathlib import Path; import hashlib,json; r=Path.home()/'cloud32b/evidence'; print(json.dumps({p.relative_to(r).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(r.rglob('*')) if p.is_file()},sort_keys=True))"
remote=shlex.join(['python3','-c',script])
before=json.loads(subprocess.check_output(ssh+[target,remote]))
subprocess.run(['rsync','-rt','--info=stats2','-e',shlex.join(ssh),target+':cloud32b/evidence/',str(dest)+'/'],check=True)
after=json.loads(subprocess.check_output(ssh+[target,remote]))
local={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(dest.rglob('*')) if p.is_file()}
receipt=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_instance=(c/'instance-id').read_text().strip(),label=label,destination=str(dest),source_stable=before==after,byte_verified=before==after==local,file_count=len(local),source_inventory=after)
(c/('export-'+label+'-receipt.json')).write_text(json.dumps(receipt,indent=2)+'\n')
assert before==after==local,'Source/export differs: no collection advance permitted'
print('Verified export:',label,len(local),'files',flush=True)
