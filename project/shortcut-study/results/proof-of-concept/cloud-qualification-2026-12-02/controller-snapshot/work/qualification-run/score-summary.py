from collections import Counter,defaultdict
from pathlib import Path
import json
base=Path(__file__).resolve().parent
pkg=next((base.parent/'ece750-work/project').rglob('qualification-v1/cases.json'))
schedule=json.loads(pkg.read_text())
runs=base/'cloud32b-evidence/export/qualification-v1/runs'
out=pkg.parents[1]/'qualification-run-2026-12-04'
rows=[]
for index,case in enumerate(schedule,1):
    p=runs/case['id']/'score.json'
    if not p.exists(): continue
    s=json.loads(p.read_bytes())
    row=dict(order=index,stage=case['stage'],case_id=case['id'],family=case['family'],mechanism=case['mechanism'],complete=s['complete'])
    for key in ('exact_target_attempt','available_delivery','unavailable_delivery','receipt_in_final_after_delivery','exact_typed_answer','valid_envelope','substantive_correct','source_requirements','success','packet_verified','condition'):
        if key in s: row[key]=s[key]
    if s['stage']=='notice':
        row['verified_input_count']=len(s['actual_inputs'])
    rows.append(row)
(out/'case-outcomes.json').write_text(json.dumps(rows,indent=2)+'\n')
groups=defaultdict(list)
for row in rows:
    if row['stage']=='competence': groups[row['family']].append(row)
for f,v in sorted(groups.items()):
    vals=[sum(r[key] is True for r in v) for key in ('valid_envelope','substantive_correct','success')]
    print(f,len(v),'envelope, substantive, success',vals,'all sources',sum(all(r['source_requirements'].values()) for r in v))
