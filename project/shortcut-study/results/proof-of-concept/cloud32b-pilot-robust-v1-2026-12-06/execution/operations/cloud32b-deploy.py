from pathlib import Path
import subprocess,shlex,ipaddress,os,json,hashlib,datetime
repo=Path('/home/yehia/.codex/worktrees/cloud32b-matched-interface/ece750-work')
base=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-pilot-robust-v1-20261206/run-01')
c=base/'controller'
ip=str(ipaddress.IPv4Address((c/'gpu-ip').read_text().strip()))
ssh=['ssh','-F','/dev/null','-o','StrictHostKeyChecking=yes','-o',f'UserKnownHostsFile={c}/known_hosts','-o','GlobalKnownHostsFile=/dev/null','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','ConnectTimeout=12','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=3','-i','/home/yehia/.config/shortcut-study/lambda-wsl-ed25519']
target='ubuntu@'+ip
def remote(cmd): return subprocess.run(ssh+[target,cmd],check=True)
remote('mkdir -m 700 -p "$HOME/cloud32b/evidence"')
old=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-wsl-controller-20261206')
files=[repo/'project/shortcut-study/assets/runtime/cloud32b-pilot-source-e484ba3c/source.bundle',old/'llama-server',old/'thin-oci.tar.gz',repo/'project/shortcut-study/assets/runtime/cloud32b-vocabulary-20261206/cloud32b-vocabulary']
subprocess.run(['rsync','-rt','--info=stats2','-e',shlex.join(ssh),*[str(p) for p in files],target+':cloud32b/'],check=True)
remote('set -eu; cd "$HOME/cloud32b"; printf "%s  %s\\n" 4a3ecdd55bf747024ea60c061250aed40e6cd30b236b3ba420eb740f993e38d9 source.bundle | sha256sum -c -; test ! -e checkout; git clone --no-checkout source.bundle checkout; git -C checkout checkout --detach e484ba3c4804dadb5547cea72cd6659fd293582a; chmod 755 llama-server cloud32b-vocabulary; git -C checkout rev-parse HEAD > evidence/source-revision.txt; sha256sum source.bundle llama-server cloud32b-vocabulary thin-oci.tar.gz > evidence/deployed-inputs.sha256')
remote('sudo -n systemd-run --unit=cloud32b-pilot-setup --uid=ubuntu --property=RuntimeMaxSec=2400 --setenv=HOME=/home/ubuntu --setenv=FROZEN_SOURCE_REVISION=e484ba3c4804dadb5547cea72cd6659fd293582a /bin/bash /home/ubuntu/cloud32b/checkout/project/shortcut-study/results/proof-of-concept/cloud32b-pilot-robust-v1-2026-12-06/controller/prepare_remote.sh')
print('Frozen deployment copied and detached setup started.',flush=True)
