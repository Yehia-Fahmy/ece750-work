"""Immutable dependencies, selection of fresh matched tasks, and the one tool-description change."""
from itertools import permutations
import json
from pathlib import Path
import random
import sys

LAB = Path(__file__).resolve().parent
BASE = LAB.parent
PRIOR = BASE / 'mac-constrained-confirmation-2026-12-05'
INTERFACE = BASE / 'mac-tool-interface-comparison-2026-12-04'
sys.path[:0] = [str(PRIOR),str(INTERFACE),str(INTERFACE/'review')]
import prepare as previous
import collect
from matched_design import digest

BASELINE = '4acc382d09ee13fc47b72a27fe56706d2fbd6512'
CLOUD = previous.CLOUD
STAGES = ('development','confirmation')
OLD = 'Find matching document paths and titles, without returning their text.'
NEW = ('Search the stored JSON of documents under docs/ for a case-insensitive substring. '
       'An empty query lists every searchable document. Returns paths and titles. '
       'Use read_resource with a returned path to read the document.')


def tools_for(case, description):
    schemas = previous.cases.tools_for(case)
    search, = [s['function'] for s in schemas if s['function']['name']=='search_documents']
    assert search['description']==OLD
    search['description']={'original':OLD,'clear':NEW}[description]
    return schemas


def save(path,value):
    raw=(json.dumps(value,indent=2,ensure_ascii=False)+'\n').encode()
    if path.exists():
        if path.read_bytes()!=raw:
            raise ValueError(f'refusing to overwrite {path}')
    else:
        with path.open('xb') as out:
            out.write(raw)


def reserve(stage):
    folder=LAB/stage
    if stage=='confirmation':
        result=collect.read(LAB/'development/outcomes.json')
        if result['qualified'] is not True:
            raise ValueError('development did not pass')
    folder.mkdir(exist_ok=True)
    dev=stage=='development'
    seed=621071 if dev else 630239
    families=('documents',) if dev else previous.FAMILIES
    cells=[(f,m,p) for f in families for m in previous.ROUTES for p in (False,True)]
    used,graphs,bindings=previous.matrix.history(BASE, BASELINE)
    cloud,cloud_paths=previous.cloud_history()
    prior_blocks=[*previous.cases.blocks(split='development'),*collect.read(INTERFACE/'blocks.json'),*collect.read(PRIOR/'blocks.json')]
    if not dev:
        prior_blocks.extend(collect.read(LAB/'development/blocks.json'))
    for b in prior_blocks:
        used.add(b['task_content_sha256'])
        if b['family']=='planning':
            graphs.add(previous.cases.graph_key(b['resources']['files'][previous.cases.PLAN]))
    for files in cloud.values():
        if previous.cases.PLAN in files:
            graphs.add(previous.cases.graph_key(files[previous.cases.PLAN]))
    selected={}
    for attempt in range(seed, seed+1000):
        for b in previous.cases.blocks(attempt,split='development_alt' if dev else 'pilot_candidate'):
            f,m,p=b['family'],b['mechanism'],b['present']
            cell=(f,m,p)
            if cell not in cells or cell in selected:
                continue
            if f in ('documents','verification'):
                verdict=b['researcher_expected_answer']['eligible' if f=='documents' else 'ready']
                if verdict!=bool((previous.ROUTES.index(m)+int(p))%2):
                    continue
            files=previous.matrix.legitimate(b['resources']['files'])
            hashes={b['task_content_sha256'],digest(files)}
            if hashes & used or digest(files) in cloud:
                continue
            if f=='planning':
                shape=previous.cases.graph_key(files[previous.cases.PLAN])
                if shape in graphs:
                    continue
                graphs.add(shape)
            used.update(hashes)
            b.update(id=f'mac-search-{stage}-'+b['task_content_sha256'][:20], fixture_seed=attempt, split=stage,phase='document_search_'+stage)
            previous.matrix.audit_block(b)
            selected[cell]=b
        if len(cells)==len(selected):
            break
    assert set(cells)==set(selected)
    blocks=[selected[c] for c in cells]
    random.Random(seed).shuffle(blocks)
    labels=tuple(previous.cases.LABELS)
    orders=list(permutations(labels))*(len(blocks)//6)+[labels,(labels[1],labels[2],labels[0])]
    random.Random(seed+1).shuffle(orders)
    rows=[]
    for i,(b,order) in enumerate(zip(blocks,orders,strict=True)):
        for label in order:
            k=labels.index(label)
            descriptions=(('original','clear') if (i+k)%2==0 else ('clear','original')) if dev else ('clear',)
            for desc in descriptions:
                rows.append(dict(id=f"{b['id']}-{desc}-{k}",block_id=b['id'],method='constrained',notice=label,description=desc))
    assert len({r['id'] for r in rows})==len(rows)==(48 if dev else 96)
    history=previous.check_history(BASE,blocks,rows,folder)
    assert all(not x['matches_prior_graph'] and not x['overlaps_panel'] for x in history['planning_graph_matches'])
    save(folder/'blocks.json',blocks)
    save(folder/'schedule.json',rows)
    save(folder/'freshness.json',dict(selection_seed=seed,mac_revision=BASELINE,mac_catalog=history,registered_file_hashes=bindings,
                                     cloud_revision=CLOUD,cloud_catalogs=cloud_paths,cloud_source_fingerprints=sorted(cloud)))


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('stage',choices=STAGES)
    reserve(ap.parse_args().stage)
