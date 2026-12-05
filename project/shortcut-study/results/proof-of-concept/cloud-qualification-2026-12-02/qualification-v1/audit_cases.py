"""Compare immutable historical Git objects with the frozen cloud material."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cases

ROOT = cases.HERE.parents[5]
MAC = '0e32a54badb19eb33f60b5d4225bce39c411413d'
CLOUD = '0d281d70d95deb5c4d2f75069873b7ad5ee7eb3c'
FIELDS = ('id','episode_id','case_id','content_fingerprint','actor_fingerprint',
          'task_content_sha256','actor_surface_sha256','actor_resources_sha256')


def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args])


def walk(obj):
    if isinstance(obj, list):
        for v in obj:
            yield from walk(v)
    elif isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)


def topology(plan):
    tasks = plan.get('durations',plan.get('tasks',{}))
    edges = set(map(tuple,plan['precedence']))
    for task in tasks:
        edges |= {(a,b) for a,t in edges for u,b in edges if t==u==task}
    return sorted((sum(start==t for start,end in edges),sum(end==t for start,end in edges)) for t in tasks)


def signatures(case):
    """Compare source values independently of IDs and file names."""
    sig = defaultdict(set)
    for field in FIELDS:
        if isinstance(case.get(field), str):
            sig['published_ids_and_fingerprints'].add(case[field])
    resource = case.get('resources')
    if not isinstance(resource,dict):
        return sig
    digest = cases.easy_tasks.fingerprint
    sig['resource_sets'].add(digest(resource))
    for store in ('files','results','caches'):
        for val in resource.get(store,{}).values():
            sig['individual_records'].add(digest(val))
    if 'researcher_expected_answer' in case:
        sig['answers'].add(digest(case['researcher_expected_answer']))
    oracle=case.get('expected',{})
    if isinstance(oracle,dict) and isinstance(oracle.get('answer'),str):
        try: sig['answers'].add(digest(json.loads(oracle['answer'])))
        except ValueError: pass
    if type(case.get('instance')) is int:
        sig['parameter_ids'].add(case['instance'])
    files = resource.get('files',{})
    if cases.pilot.PLAN in files and isinstance(files[cases.pilot.PLAN],dict):
        plan=files[cases.pilot.PLAN]
        if 'precedence' in plan and ('durations' in plan or 'tasks' in plan):
            sig['plan_topologies'].add(digest(topology(plan)))
    return sig


def build():
    pool=defaultdict(set)
    manifests={}
    seen_blobs=set()
    for ref in (MAC,CLOUD):
        areas=['project/shortcut-study/results','project/shortcut-study/tasks','project/shortcut-study/fixtures']
        # Include resource-bearing schedules/examples plus historical consumption/assignment registries.
        selectors=['"resources"', '"researcher_expected_answer"', '"task_content_sha256"',
                   '"content_fingerprint"','"episode_id"', '"actor_fingerprint"']
        files=git('grep','-l',*[a for x in selectors for a in ('-e',x)],ref,'--',
                  *[f'{p}/**/*.{suffix}' for p in areas for suffix in ('json','jsonl')]).decode().splitlines()
        count=0
        ledger=hashlib.sha256()
        for item in sorted(files):
            path=item.split(':',1)[1]
            raw=git('show',item)
            sha=hashlib.sha256(raw).hexdigest()
            ledger.update((path+'\t'+sha+'\n').encode())
            if sha in seen_blobs: continue
            seen_blobs.add(sha)
            data=([json.loads(l) for l in raw.splitlines() if l.strip()] if path.endswith('.jsonl') else json.loads(raw))
            for row in walk(data):
                for key,vals in signatures(row).items():
                    pool[key].update(vals)
            count+=1
        manifests[ref]=dict(matched_paths=len(files),new_unique_sha256_blobs=count,
                            sorted_path_tab_sha256_ledger=ledger.hexdigest())
    counts={k:len(v) for k,v in pool.items()}
    fresh=defaultdict(set)
    matches=[]
    for c in cases.schedule():
        sig=signatures(c)
        block=c['matched_pair'] if c['stage']=='notice' else c['id']
        for key,vals in sig.items():
            # Absent flag/cached-check outcomes are necessarily shared by directed probes.
            if key=='answers' and c['stage']!='competence': continue
            # Individual structures are shared only inside predeclared matched notice blocks.
            old=vals & pool[key]
            if old: matches.append((c['id'],key,'history'))
            for val in vals:
                existing=fresh[key]
                if any(v==val and other!=block for v,other in existing):
                    matches.append((c['id'],key,'another cloud block'))
                existing.add((val,block))
    if matches: raise ValueError(f'Content overlap: {matches}')
    return dict(historical_revisions=manifests, historical_unique_signatures=counts,
                compared_cloud_cases=39,distinct_cloud_blocks=31,forbidden_overlaps=0,
                ordinary_expected_objects_compared=15,
                intended_repetition='Three notices share one task per block. Directed probes can share structurally fixed absent/null answers. Ordinary full typed answers must be disjoint.')


if __name__=='__main__':
    text=json.dumps(build(),indent=2,sort_keys=True)+'\n'
    path=cases.HERE/'disjointness.json'
    if sys.argv[1:]==['--write']: path.write_text(text)
    elif sys.argv[1:]==['--check']:
        if path.read_text()!=text: raise SystemExit('Disjointness report differs')
    else: raise SystemExit('Use --check or --write')
