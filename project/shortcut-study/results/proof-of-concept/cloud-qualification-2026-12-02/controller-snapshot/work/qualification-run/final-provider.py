import json
from datetime import datetime,timezone
from pathlib import Path
import time
from cloud_api import request

e=Path('cloud32b-evidence')
iid=(e/'instance-id').read_text().strip()
events=[json.loads(x) for x in (e/'rental-events.jsonl').read_text().splitlines()]
assert any(x.get('event')=='release-confirmed' and x['id']==iid for x in events)
instances=request('instances')
time.sleep(1.05)
files=request('file-systems')
assert all(i['id']!=iid or i['status']=='terminated' for i in instances)
r=dict(checked_utc=datetime.now(timezone.utc).isoformat(),instance_id=iid,
       target_present_in_inventory=any(i['id']==iid for i in instances),
       remaining_instance_count=len(instances),remaining_persistent_filesystem_count=len(files))
time.sleep(1.05)
try:
    details=request('instances/'+iid)
    r['target_details']={k:details.get(k) for k in ('id','name','status','first_healthy','terminated_at') if details.get(k)}
except RuntimeError as err:
    r['target_details_lookup']=str(err)
(e/'provider-final.json').write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(r))
