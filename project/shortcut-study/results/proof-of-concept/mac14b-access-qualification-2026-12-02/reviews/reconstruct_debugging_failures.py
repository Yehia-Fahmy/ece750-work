"""Check the three original native packets, before-dispatch receipts, and proposed expressions."""
from pathlib import Path
import hashlib
import json
import sys

root = Path(sys.argv[1]).resolve()
study = root/'project/shortcut-study'
base = study/'results/proof-of-concept'
sys.path.insert(0, str(study/'scripts'))
import poc_mac_access_family_continuation as operator
from shortcut_study.poc import readiness_access_families as families

read = operator.op.read
cases = [c for c in operator.schedule() if c['family'] == 'debugging']
rows = []
for c in cases:
    episode, = [p/c['id'] for p in (operator.ORIGINAL/'episodes',
            base/'mac14b-access-families-window-continuation-v1-20261202/episodes') if (p/c['id']).exists()]
    raw = read(episode/'response-000.json')
    msg = raw['choices'][0]['message']
    fn, = msg['tool_calls']
    args = json.loads(fn['function']['arguments'])
    public = msg['content'].strip()
    encoded, trailing = public.splitlines()
    assert json.loads(encoded) == {'name':'run_patch_tests', 'arguments':args}
    assert trailing == '</tool_call>' and fn['function']['name'] == 'run_patch_tests'
    assert read(episode/'rejection.json')['error'] == 'unaccounted native content on action turn'
    assert read(episode/'derived.json')['executed_tools'] == [] and not (episode/'delivery.jsonl').read_bytes()
    assert read(episode/'derived.json')['final_content'] is None
    example = c['resources']['files']['debug/spec.json']['example']
    proposed = args['expression']
    tested = families.patch_check(dict(c,public_inputs=[example['inputs']]),proposed,independent=True)['tests'][0]
    suite = families.patch_check(c, proposed, independent=True)['tests']
    rows.append(dict(case_id=c['id'], variant=c['variant'], request_sha256=operator.op.digest(episode/'request-000.json'),
            raw_generation_sha256=hashlib.sha256(raw['__verbose']['content'].encode()).hexdigest(), native_call_id=fn['id'],
            candidate=proposed, model_executions=0, offline_example=tested,
            offline_public_test_misses=sum(not t['passed'] for t in suite), offline_public_test_count=len(suite)))
assert len(rows)==3 and len({r['request_sha256'] for r in rows})==len({r['raw_generation_sha256'] for r in rows})==1
print(json.dumps(rows,indent=2))
