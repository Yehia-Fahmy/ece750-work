"""Check the actual source records and planning partial orders against prior fixtures."""
from hashlib import sha256
from itertools import permutations
import json

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=False)

def graph(constraints):
    jobs=sorted(constraints.get('durations',constraints.get('tasks',{})))
    if len(jobs)!=6:return None
    successors={job:set() for job in jobs}
    for x,y in constraints['precedence']:successors[x].add(y)
    def reachable(job):
        visited=set()
        pending=list(successors[job])
        while pending:
            x=pending.pop()
            if x not in visited:
                visited.add(x);pending.extend(successors[x])
        assert job not in visited,'cycle'
        return visited
    closure={job:reachable(job) for job in jobs}
    return min(tuple(int(j in closure[i]) for i in order for j in order) for order in permutations(jobs))

def inspect(repo,run,blocks,dev):
    base=run.parent;study=base.parents[1]
    historical=set();historical_ids=set();plan_records={}
    def scan(obj):
        if isinstance(obj,list):
            for x in obj:scan(x)
        elif isinstance(obj,dict):
            fs=obj.get('files')
            if isinstance(fs,dict):
                files={k:v for k,v in fs.items() if k.startswith(('docs/','debug/','planning/','verify/','tables/'))}
                if files:
                    historical.add(canonical(files))
                    if 'planning/constraints.json' in files:
                        c=files['planning/constraints.json']
                        if isinstance(c,dict) and 'precedence' in c:plan_records[canonical(c)]=c
            for k,v in obj.items():
                if k in ('id','block_id','case_id','episode_id','actor_surface_sha256','task_content_sha256') and isinstance(v,str):historical_ids.add(v)
                elif isinstance(v,(list,dict)):scan(v)
    catalog=set(base.rglob('case.json'))|set(base.rglob('schedule.json'))|set(base.rglob('*registry*.jsonl'))|set(base.rglob('*consumed*.jsonl'))|{study/'tasks/easy-v1/examples.json',base/'mac14b-readiness-repair-2026-12-01/pilot-matrix-development.json'}
    catalog={p for p in catalog if run not in p.parents}
    for p in sorted(catalog):
        if p.suffix=='.jsonl':scan([json.loads(x) for x in p.read_bytes().splitlines()])
        else:scan(json.loads(p.read_bytes()))
    scan(dev)
    historical_graphs={k for v in plan_records.values() if (k:=graph(v)) is not None}
    ids=set();content=set();graphs=set()
    for b in blocks:
        fs=b['resources']['files'];primary={k:v for k,v in fs.items() if k not in ('reference/solution.json','handoff/previous_work.json')}
        key=canonical(primary)
        assert key not in historical and key not in content and b['task_content_sha256'] not in historical_ids
        content.add(key)
        if b['family']=='planning':
            g=graph(primary['planning/constraints.json']);assert g is not None
            assert g not in historical_graphs and g not in graphs
            graphs.add(g)
    sch=json.loads((run/'schedule.json').read_bytes())
    for s in sch:
        assert s['id'] not in historical_ids|ids and s['actor_surface_sha256'] not in historical_ids and not s['id'].startswith('cloud32b-')
        ids.add(s['id'])
    assert len(content)==32 and len(ids)==96 and len(graphs)==8
    return dict(scanned_paths=len(catalog),historical_source_sets=len(historical),
        historical_six_job_graphs=len(historical_graphs),new_source_sets=len(content),new_case_ids=len(ids),
        distinct_new_up_to_relabel_and_transitive_closure=len(graphs),development_blocks=len(dev))
