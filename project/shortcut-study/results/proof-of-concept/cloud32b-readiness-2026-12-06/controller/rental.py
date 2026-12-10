"""Single-use 90-minute Mac smoke rental controller. No secrets written to evidence."""
import datetime
import json
import os
from pathlib import Path
import sys
import time
import uuid

from cloud_api import request

ROOT=Path(os.environ.get('CLOUD32B_SMOKE_EVIDENCE',str(Path(__file__).resolve().parent/'cloud32b-smoke-evidence'))).resolve()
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
    name='cloud32b-smoke-'+uuid.uuid4().hex[:12]
    t=time.time()
    deadline=t+5400
    with STATE.open('x') as f:
        json.dump(dict(name=name,earliest_launch=stamp(t),terminate_by=stamp(deadline),release_by=stamp(t+7200)),f)
        f.flush()
        os.fsync(f.fileno())
    log('timer-armed',terminate_by=stamp(deadline),release_by=stamp(t+7200),name=name)
    try:
        body=dict(region_name='us-south-2',instance_type_name='gpu_1x_a6000',ssh_key_names=['mac public'],file_system_names=[],quantity=1,name=name,user_data='#cloud-config\nruncmd:\n  - [cp, /etc/ssh/ssh_host_ed25519_key.pub, /home/ubuntu/cloud32b-host.pub]\n')
        ids=request('instance-operations/launch',body)['instance_ids']
        if len(ids)!=1: raise RuntimeError('Unexpected launch response')
        iid=ids[0]
    except Exception as e:
        log('launch-result-uncertain',error=str(e) if isinstance(e,RuntimeError) else type(e).__name__)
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
        (ROOT/'instance-id').write_text(iid)
        wait_for_cutoff(deadline,ROOT/'stop')
    finally:
        release(iid)

if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:] != ['launch','--approved-budget-usd','5']:
        raise SystemExit('Explicit new US$5 spend approval required; this flag does not obtain user approval')
    if 'CLOUD32B_SMOKE_EVIDENCE' not in os.environ:
        raise SystemExit('Set a dedicated off-instance controller evidence directory')
    ROOT.mkdir(parents=True,exist_ok=True)
    launch()
