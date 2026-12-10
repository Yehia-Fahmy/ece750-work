"""Arm a separate systemd cleanup timer before launching the paid controller."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import uuid


def start(root, run=subprocess.run):
    root=Path(root).resolve()
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    info=root.stat()
    if info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)&0o077:
        raise SystemExit('Owner-only evidence directory required')
    if any(root.iterdir()):
        raise SystemExit('Fresh empty controller directory required')
    identity='cloud32b-wsl-'+uuid.uuid4().hex[:12]
    timer=identity+'-cutoff'
    monitor=identity+'-monitor'
    script=str(Path(__file__).with_name('rental.py').resolve())
    env='CLOUD32B_QUALIFICATION_EVIDENCE='+str(root)
    record={'controller_unit':identity+'.service','cleanup_timer':timer+'.timer',
            'cleanup_unit':timer+'.service','monitor_unit':monitor+'.service',
            'root':str(root),'mac_required':False,
            'controller_start_unix':time.time(),
            'cutoff_seconds_after_timer_start':19800,'budget_usd':10}
    with (root/'services.json').open('x') as f:
        json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    # A lingering user manager keeps both units alive after SSH disconnects.
    run(['systemd-run','--user','--unit='+timer,'--on-active=330min',
         '--timer-property=AccuracySec=1s','--setenv='+env,
         '--property=UMask=0077','--property=Restart=on-failure',
         '--property=RestartSec=10s',sys.executable,'-B',script,'recover'],check=True)
    run(['systemctl','--user','is-active','--quiet',timer+'.timer'],check=True)
    run(['systemd-run','--user','--unit='+monitor,'--setenv='+env,
         '--property=UMask=0077','--property=RuntimeMaxSec=8h',
         sys.executable,'-B',str(Path(script).with_name('monitor.py'))],check=True)
    run(['systemd-run','--user','--unit='+identity,'--setenv='+env,
         '--property=UMask=0077','--property=TimeoutStopSec=180s',
         '--property=ExecStopPost='+sys.executable+' -B '+script+' recover',
         sys.executable,'-B',script,'launch','--approved-budget-usd','10'],check=True)
    print(json.dumps(record,indent=2))


if __name__=='__main__':
    if len(sys.argv)!=4 or sys.argv[2:]!=['--approved-budget-usd','10']:
        raise SystemExit('usage: start_detached.py NEW_STATE_DIR --approved-budget-usd 10')
    start(sys.argv[1])
