"""Inspect the sealed stage and the Mac lease immediately after the operator exits."""
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import sys

read = lambda p: json.loads(p.read_bytes())
run = Path(sys.argv[1]).resolve()
if not (run/'evidence-manifest.json').is_file():
    raise ValueError('missing sealed evidence')
common = subprocess.check_output(['git','rev-parse','--path-format=absolute','--git-common-dir'],text=True).strip()
lock = Path(common).parent / 'project/runs/shortcut-study/gpu.lock'
with lock.open('rb') as stream:
    fcntl.flock(stream,fcntl.LOCK_EX | fcntl.LOCK_NB)
    lease = read(lock.with_suffix('.lock.json'))
    if lease['status'] != 'released' or lease['run_id'] != run.name:
        raise ValueError('wrong last lease state')
    cleanup = read(run/'server/cleanup.json')
    ready = read(run/'server/ready.json')
    ack = json.loads(cleanup['acknowledgement'])
    assertion = read(run/'idle-assertion.json')
    ended = read(run/'idle-assertion-ended.json')
    if (not cleanup['confirmed'] or cleanup['guardian_exit'] != 0 or ack['reaped'] is not True or
            ack['pid'] != ready['pid'] or ended['pid'] != assertion['caffeinate_pid']):
        raise ValueError('incomplete shutdown evidence')
    port = read(run/'planned-config.json')['command']
    port = int(port[port.index('--port')+1])
    listener = subprocess.run(['/usr/sbin/lsof','-nP','-iTCP:'+str(port),'-sTCP:LISTEN'], capture_output=True)
    if listener.returncode != 1 or listener.stdout or listener.stderr:
        raise ValueError('listener still present or could not be checked')
    pm = subprocess.check_output(['/usr/bin/pmset','-g','assertions'],text=True)
    if 'pid '+str(assertion['caffeinate_pid'])+'(caffeinate)' in pm:
        raise ValueError('study sleep assertion still present')
    print(json.dumps(dict(verified_at=datetime.now(timezone.utc).isoformat(),run=run.name,port=port,
          manifest_sha256=hashlib.sha256((run/'evidence-manifest.json').read_bytes()).hexdigest(),
          lease={k:lease[k] for k in ('run_id','status','acquired_at','released_at')},
          placement=ready['placement']['offload'],server_ack=ack,guardian_exit=cleanup['guardian_exit'],
          sleep_assertion_exit=ended,matched_assertion_absent=True,shared_lock_acquired=True,
          no_tcp_listener=True),indent=2))
