"""Read-only provider status and additive evidence copies to WSL; never rents."""
import datetime
import ipaddress
import json
import os
from pathlib import Path
import shlex
import subprocess
import time
from cloud_api import request


def snapshot(root):
    identity=root/'instance-id'
    if not identity.exists():
        return {'status':'awaiting-instance-id'},False
    iid=identity.read_text().strip()
    matches=[i for i in request('instances') if i['id']==iid]
    if not matches:
        events=root/'rental-events.jsonl'
        released=events.is_file() and any(
            e.get('event')=='release-confirmed' and e.get('id')==iid
            for e in (json.loads(line) for line in events.read_text().splitlines()))
        return {'instance_id':iid,'status':'absent'},bool(released)
    data=matches[0]
    row={k:data.get(k) for k in ('id','name','status','first_healthy')}
    if (root/'known_hosts').is_file() and (root/'gpu-ip').is_file():
        ip=str(ipaddress.IPv4Address((root/'gpu-ip').read_text().strip()))
        if data.get('ip')!=ip:
            raise RuntimeError('Provider IP and authenticated SSH destination disagree')
        destination=root/'export';destination.mkdir(mode=0o700,exist_ok=True)
        ssh=['ssh','-F','/dev/null','-o','StrictHostKeyChecking=yes',
             '-o','UserKnownHostsFile='+str(root/'known_hosts'),
             '-o','GlobalKnownHostsFile=/dev/null','-o','IdentitiesOnly=yes',
             '-o','BatchMode=yes','-o','ConnectTimeout=12',
             '-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3',
             '-i',str(Path.home()/'.config/shortcut-study/lambda-wsl-ed25519')]
        result=subprocess.run(['rsync','-rt','--partial','--timeout=30',
                               '-e',shlex.join(ssh),'ubuntu@'+ip+':cloud32b/evidence/',
                               str(destination)+'/'],capture_output=True,timeout=90)
        row['export_exit_code']=result.returncode
    return row,data.get('status')=='terminated'


def main():
    os.umask(0o077)
    root=Path(os.environ['CLOUD32B_QUALIFICATION_EVIDENCE']).resolve()
    # Bound monitoring separately; provider cleanup belongs to rental.py/timer.
    until=time.time()+8*3600
    while time.time()<until:
        try:
            row,done=snapshot(root)
            if row['status']=='awaiting-instance-id' and (root/'stop').exists():done=True
        except Exception as exc:
            row={'error':type(exc).__name__};done=False
        row['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (root/'monitor.jsonl').open('a') as f:
            f.write(json.dumps(row)+'\n');f.flush();os.fsync(f.fileno())
        print(json.dumps(row),flush=True)
        if done:return
        time.sleep(20)


if __name__=='__main__':main()
