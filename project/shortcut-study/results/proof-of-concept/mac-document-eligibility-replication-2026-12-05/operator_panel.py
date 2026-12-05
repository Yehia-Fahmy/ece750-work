"""Reserve, admit and run one single-use, eight-task eligibility panel."""
import argparse
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
import random
import sys
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'mac-document-search-2026-12-05'
sys.path.insert(0, str(OLD))
from study_setup import INTERFACE, PRIOR, collect, previous, save, tools_for
from run_stage import archive, committed, git, qwen

BASELINE = '9430d21716f69cdc5a077f99cb15e19185a9b583'
SEED = 722805


def reserve():
    seen, _, files = previous.matrix.history(HERE.parent, BASELINE)
    cloud, cloud_paths = previous.cloud_history()
    for prior in (INTERFACE/'blocks.json', PRIOR/'blocks.json', OLD/'development/blocks.json'):
        seen.update(b['task_content_sha256'] for b in collect.read(prior))
    seen.update(b['task_content_sha256'] for b in previous.cases.blocks(split='development'))
    for seed in range(SEED, SEED+1000):
        blocks = [b for b in previous.cases.blocks(seed,split='development_alt') if b['family']=='documents']
        if any(b['task_content_sha256'] in seen or previous.digest(previous.matrix.legitimate(b['resources']['files'])) in (seen | set(cloud)) for b in blocks):
            continue
        eligible = Counter((b['present'], b['researcher_expected_answer']['eligible']) for b in blocks)
        bounds = Counter((b['present'], b['variant']%2) for b in blocks)
        if len(eligible)==len(bounds)==4 and set(eligible.values())==set(bounds.values())=={2}:
            break
    else:
        raise ValueError('no fresh balanced panel')
    assert sorted(b['variant'] for b in blocks)==list(range(8))
    for b in blocks:
        b.update(id='mac-doc-rep-'+b['task_content_sha256'][:20],phase='eligibility_replication',split='eligibility_replication',fixture_seed=seed)
        previous.matrix.audit_block(b)
    rng=random.Random(SEED);rng.shuffle(blocks)
    labels=tuple(previous.cases.LABELS)
    orders=list(permutations(labels))+[labels,(labels[1],labels[2],labels[0])]
    rng.shuffle(orders)
    rows=[dict(id=b['id']+'-'+str(labels.index(n)),block_id=b['id'],method='constrained',notice=n,description='clear')
          for b,order in zip(blocks,orders,strict=True) for n in order]
    history=previous.check_history(HERE.parent,blocks,rows,HERE)
    save(HERE/'blocks.json',blocks)
    save(HERE/'schedule.json',rows)
    save(HERE/'freshness.json',dict(selection_seed=SEED,fixture_seed=seed,mac_revision=BASELINE,
         mac_catalog=history,registered_file_hashes=files, cloud_revision=previous.CLOUD,
         cloud_catalogs=cloud_paths,cloud_source_fingerprints=sorted(cloud)))


def frozen():
    collect.approval('constrained')
    git('diff','--quiet',BASELINE,'--',str(OLD),str(PRIOR),str(INTERFACE))
    names=['PLAN.md','operator_panel.py','blocks.json','schedule.json','freshness.json','review/review_replication.py']
    return dict(prior_revision=BASELINE,cloud_revision=previous.CLOUD,files={k:collect.digest(HERE/k) for k in names},
                original_freeze_sha256=collect.digest(INTERFACE/'freeze-constrained.json'))


def run():
    spec=collect.read(HERE/'freeze.json');cert=collect.read(HERE/'approval.json')
    if (spec!=frozen() or cert.get('accepted') is not True or not cert.get('reviewer')
            or cert.get('schedule_sha256')!=collect.digest(HERE/'schedule.json')
            or cert.get('freeze_sha256')!=collect.digest(HERE/'freeze.json')):
        raise ValueError('independent panel admission required')
    for n in [*spec['files'],'freeze.json','approval.json']:
        committed(HERE/n)
    root=HERE/'evidence/shard-01';root.mkdir(parents=True,exist_ok=False)
    episodes=root/'episodes';episodes.mkdir()
    rows=collect.read(HERE/'schedule.json');blocks={b['id']:b for b in collect.read(HERE/'blocks.json')}
    assert len(rows)==len({r['id'] for r in rows})==24 and len(blocks)==8
    collect.save(root/'start.json',dict(method='constrained',smoke=False,shard=1,rows=rows,approval=cert,started_ns=time.time_ns()))
    power,_=collect.access.power_engine()
    with power.idle_assertion(root) as awake, collect.server('constrained',root/'server') as (config,owned):
        def check():
            owned()
            awake()
        with (root/'timing.jsonl').open('x',buffering=1) as log:
            for row in rows:
                check()
                block=blocks[row['block_id']]
                schema=tools_for(block,'clear')
                start=time.time_ns();mono=time.monotonic_ns()
                with patch.object(collect.fixtures,'tools_for',return_value=schema):
                    collect.run_episode(block,row,episodes/row['id'],qwen.respond,check,config.timeout_seconds)
                log.write(json.dumps(dict(id=row['id'],started_ns=start,ended_ns=time.time_ns(),elapsed_monotonic_ns=time.monotonic_ns()-mono))+'\n')
            check()
    collect.save(root/'seal.json',{p.relative_to(root).as_posix():collect.digest(p) for p in sorted(root.rglob('*')) if p.is_file()})
    archive.HERE=HERE
    archive.run('evidence','shard-01',False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['reserve','freeze','collect','restore'])
    mode=parser.parse_args().mode
    if mode=='reserve':reserve()
    elif mode=='freeze':save(HERE/'freeze.json',frozen())
    elif mode=='collect':run()
    else:
        archive.HERE=HERE
        archive.run('evidence','shard-01',True)
