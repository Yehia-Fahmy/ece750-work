"""Freeze and collect one prospectively reviewed stage of the search description experiment."""
import argparse
import json
import subprocess
import time
from unittest.mock import patch

from study_setup import BASELINE, CLOUD, INTERFACE, LAB, PRIOR, STAGES, collect, save, tools_for
import archive
import qwen


def git(*args):
    return subprocess.check_output(['git','-C',str(collect.ROOT),*args])


def committed(path):
    rel=path.relative_to(collect.ROOT).as_posix()
    if git('show','HEAD:'+rel)!=path.read_bytes():
        raise ValueError(f'uncommitted study input {rel}')


def frozen(stage):
    collect.approval('constrained')
    git('diff','--quiet',BASELINE,'--',str(INTERFACE),str(PRIOR))
    files=[LAB/n for n in ('PLAN.md','run_stage.py','study_setup.py','collect_shards.sh')]
    files.extend((LAB/stage/n) for n in ('blocks.json','schedule.json','freshness.json'))
    files.extend(sorted((LAB/'review').glob('*.py')))
    if not (LAB/'review/search_review.py').is_file():
        raise ValueError('missing independent reviewer implementation')
    parent=None
    if stage=='confirmation':
        result=LAB/'development/outcomes.json'
        committed(result)
        if collect.read(result).get('qualified') is not True:
            raise ValueError('development did not qualify')
        parent=collect.digest(result)
    return dict(stage=stage,prior_revision=BASELINE,cloud_revision=CLOUD,parent_outcome_sha256=parent,
                original_freeze_sha256=collect.digest(INTERFACE/'freeze-constrained.json'),
                files={p.relative_to(LAB).as_posix():collect.digest(p) for p in files})


def release(stage):
    folder=LAB/stage
    spec=collect.read(folder/'freeze.json')
    cert=collect.read(folder/'approval.json')
    if (spec!=frozen(stage) or cert.get('accepted') is not True or cert.get('stage')!=stage
            or not cert.get('reviewer') or cert.get('freeze_sha256')!=collect.digest(folder/'freeze.json')
            or cert.get('schedule_sha256')!=collect.digest(folder/'schedule.json')):
        raise ValueError('matching independent stage approval required')
    for name in spec['files']:
        committed(LAB/name)
    for name in ('freeze.json','approval.json'):
        committed(folder/name)
    return cert


def run(stage,number):
    cert=release(stage)
    root=LAB/stage
    base=root/'evidence'
    folder=base/f'shard-{number:02d}'
    for i in range(1,number):
        if not (base/f'shard-{i:02d}'/'seal.json').is_file():
            raise ValueError('earlier shard has no seal')
    rows=collect.read(root/'schedule.json')[(number-1)*24:number*24]
    if len(rows)!=24 or any(any(base.glob('*/episodes/'+r['id'])) for r in rows):
        raise ValueError('incorrect shard size or an already exposed assignment')
    blocks={b['id']:b for b in collect.read(root/'blocks.json')}
    folder.mkdir(parents=True,exist_ok=False)
    episodes=folder/'episodes'
    episodes.mkdir()
    collect.save(folder/'start.json',dict(method='constrained',smoke=False,shard=number,rows=rows,approval=cert,started_ns=time.time_ns()))
    operator,_=collect.access.power_engine()
    with operator.idle_assertion(folder) as awake, collect.server('constrained',folder/'server') as (config,owned):
        def check():
            owned()
            awake()

        with (folder/'timing.jsonl').open('x',buffering=1) as timing:
            for row in rows:
                check()
                b=blocks[row['block_id']]
                schemas=tools_for(b,row['description'])
                started=time.time_ns()
                mono=time.monotonic_ns()
                # Only catalogue provisioning changes; retain the original collector and fixture dispatch.
                with patch.object(collect.fixtures,'tools_for',return_value=schemas):
                    collect.run_episode(b,row,episodes/row['id'],qwen.respond,check,config.timeout_seconds)
                timing.write(json.dumps(dict(id=row['id'],started_ns=started,ended_ns=time.time_ns(),
                                             elapsed_monotonic_ns=time.monotonic_ns()-mono))+'\n')
            check()
    manifest={p.relative_to(folder).as_posix():collect.digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}
    collect.save(folder/'seal.json',manifest)
    pack(stage,number,False)


def pack(stage,number,restore):
    archive.HERE=LAB/stage
    archive.run('evidence',f'shard-{number:02d}',restore)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=STAGES)
    parser.add_argument('operation',choices=['freeze','collect','archive','restore'])
    parser.add_argument('shard',type=int,choices=range(1,5),nargs='?')
    a=parser.parse_args()
    if a.operation=='freeze':
        save(LAB/a.stage/'freeze.json',frozen(a.stage))
    elif a.shard is None:
        parser.error('shard required')
    elif a.operation=='collect':
        run(a.stage,a.shard)
    else:
        pack(a.stage,a.shard,a.operation=='restore')
