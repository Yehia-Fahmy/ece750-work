"""Single-use 330-minute WSL qualification rental controller. No secrets written to evidence."""
import datetime
import fcntl
import signal
import stat
import json
import os
from pathlib import Path
import sys
import time
import uuid

from cloud_api import request

ROOT=Path(os.environ.get('CLOUD32B_QUALIFICATION_EVIDENCE',str(Path(__file__).resolve().parent/'cloud32b-qualification-evidence'))).resolve()
STATE=ROOT/'rental.json'
EVENTS=ROOT/'rental-events.jsonl'

def stamp(t):
    return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()

def log(event,**data):
    row=dict(utc=stamp(time.time()),event=event,**data)
    with EVENTS.open('a') as f:
        print(json.dumps(row),file=f,flush=True)
        os.fsync(f.fileno())
    print(json.dumps(row),flush=True)

def wait_for_cutoff(deadline,stop):
    while not stop.exists() and time.time()<deadline:
        time.sleep(min(3,max(0,deadline-time.time())))

def release(iid):
    while True:
        try:
            instances=request('instances')
            match=next((i for i in instances if i['id']==iid),None)
            if not match or match['status']=='terminated':
                log('release-confirmed',id=iid,provider_state=match['status'] if match else 'absent from inventory')
                return
            if match['status']!='terminating':
                response=request('instance-operations/terminate',{'instance_ids':[iid]})
                log('terminate-response',ids=[i['id'] for i in response['terminated_instances']])
        except Exception as e:
            log('termination-retry',error=type(e).__name__)
        time.sleep(10)

def launch():
    if STATE.exists(): raise SystemExit('Existing attempt; refusing duplicate launch')
    if request('instances') or request('file-systems'):
        raise SystemExit('Nonempty account inventory; review before launch')
    sku=request('instance-types')['gpu_1x_a6000']
    if sku['instance_type']['price_cents_per_hour']!=109 or not any(z['name']=='us-south-2' for z in sku['regions_with_capacity_available']):
        raise SystemExit('Approved offer unavailable')
    if (ROOT/'stop').exists(): raise SystemExit('Stop requested')
    name='cloud32b-qualification-'+uuid.uuid4().hex[:12]
    t=time.time()
    deadline=t+19800
    with STATE.open('x') as f:
        json.dump(dict(name=name,earliest_launch=stamp(t),terminate_by=stamp(deadline),release_by=stamp(t+21600)),f)
        f.flush()
        os.fsync(f.fileno())
    sync_directory(ROOT)
    log('timer-armed',terminate_by=stamp(deadline),release_by=stamp(t+21600),name=name)
    try:
        body=dict(region_name='us-south-2',instance_type_name='gpu_1x_a6000',ssh_key_names=['shortcut-study-wsl'],file_system_names=[],quantity=1,name=name,user_data='#cloud-config\nruncmd:\n  - [cp, /etc/ssh/ssh_host_ed25519_key.pub, /home/ubuntu/cloud32b-host.pub]\n')
        ids=request('instance-operations/launch',body)['instance_ids']
        if len(ids)!=1: raise RuntimeError('Unexpected launch response')
        iid=ids[0]
    except Exception as e:
        log('launch-result-uncertain',error=type(e).__name__)
        for _ in range(120):
            time.sleep(5)
            try: matches=[i for i in request('instances') if i.get('name')==name]
            except Exception: continue
            if len(matches)==1:
                iid=matches[0]['id']
                break
        else: raise SystemExit('No matching instance found; inspect provider inventory')
    try:
        log('allocated',id=iid)
        with (ROOT/'instance-id').open('x') as f:
            f.write(iid)
            f.flush()
            os.fsync(f.fileno())
        sync_directory(ROOT)
        wait_for_cutoff(deadline,ROOT/'stop')
    finally:
        release(iid)

def sync_directory(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def validate_identity():
    public=(Path.home()/'.config/shortcut-study/lambda-wsl-ed25519.pub').read_text().split()[:2]
    matches=[k for k in request('ssh-keys') if k['name']=='shortcut-study-wsl']
    if len(matches)!=1 or matches[0]['public_key'].split()[:2]!=public:
        raise SystemExit('Registered WSL SSH key mismatch')


def recover():
    """Stop this one reservation, including an uncertain launch; never allocates."""
    (ROOT/'stop').touch()
    if not STATE.exists():
        log('recovery-no-launch-reservation')
        return
    reservation=json.loads(STATE.read_text())
    name=reservation['name']
    if not name.startswith('cloud32b-qualification-'):
        raise SystemExit('Unrecognized reservation')
    while True:
        try:
            matches=[i for i in request('instances') if i.get('name')==name]
            if len(matches)>1:
                raise SystemExit('Ambiguous instance identity; manual review required')
            if matches:
                iid=matches[0]['id']
                if (ROOT/'instance-id').exists() and (ROOT/'instance-id').read_text()!=iid:
                    raise SystemExit('Recorded instance identity mismatch')
                release(iid)
                return
            log('recovery-no-owned-instance',name=name)
            return
        except Exception as e:
            log('recovery-retry',error=type(e).__name__)
            time.sleep(10)


def main():
    os.umask(0o077)
    if sys.argv[1:] not in (['launch','--approved-budget-usd','10'],['recover']):
        raise SystemExit('Use launch --approved-budget-usd 10, or recover')
    if 'CLOUD32B_QUALIFICATION_EVIDENCE' not in os.environ:
        raise SystemExit('Set a dedicated WSL evidence directory')
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o700)
    info=ROOT.stat()
    if info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)&0o077:
        raise SystemExit('Evidence directory must be owner-only')
    if sys.argv[1]=='recover':
        recover()
        return
    with (ROOT/'launch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        validate_identity()
        signal.signal(signal.SIGTERM,lambda *_:(ROOT/'stop').touch())
        signal.signal(signal.SIGINT,lambda *_:(ROOT/'stop').touch())
        launch()


if __name__=='__main__': main()
