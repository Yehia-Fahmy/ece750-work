from pathlib import Path
import json,time
base=Path(__file__).resolve().parent/'cloud32b-evidence'
q=base/'export'
previous=None
while True:
    changes={}
    if (base/'provider-instance.json').is_file():
        changes['host']='authenticated'
    if (q/'setup.log').is_file():
        changes['setup']='in progress'
    if (q/'setup.status').is_file():
        changes['setup']=(q/'setup.status').read_text().strip()
    runs=sorted((q/'qualification-v1/runs').glob('*'))
    if runs:
        changes['opened']=len(runs)
        changes['sealed']=sum((r/'manifest.json').is_file() for r in runs)
        changes['failed']=[r.name for r in runs if (r/'failure.json').is_file()]
    changes['stages']={p.stem:p.read_text().strip() for p in (q/'control').glob('*.status')}
    if changes!=previous:
        print(time.strftime('%H:%M:%SZ',time.gmtime()), json.dumps(changes,sort_keys=True),flush=True)
        previous=changes
    if (base/'stop').is_file(): break
    time.sleep(10)
