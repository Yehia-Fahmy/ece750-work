"""Freeze inputs, collect a reserved shard exactly once, or verify its lossless archive."""
import argparse
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
COMPARISON = HERE.parent / 'mac-tool-interface-comparison-2026-12-04'
sys.path.insert(0,str(COMPARISON))
import archive
import collect
import qwen

BASELINE = 'fa1e42ecaa604698d08c1eebd0f4e525b21aa0f8'
CLOUD = '7c35bc23185c11a7e142483150c4250531b9ef7c'
METHOD = 'constrained'


def git(*args):
    return subprocess.check_output(['git','-C',str(collect.ROOT),*args])


def frozen():
    collect.approval(METHOD)
    git('diff','--quiet',BASELINE,'--',str(COMPARISON))
    inputs = ['PLAN.md','collect_shards.sh','operator_mac.py','prepare.py','blocks.json','schedule.json','freshness.json']
    review = sorted(p.relative_to(HERE).as_posix() for p in (HERE/'review').glob('*.py'))
    if 'review/confirm_review.py' not in review:
        raise ValueError('independent review program missing')
    return dict(method=METHOD, comparison_revision=BASELINE, cloud_revision=CLOUD,
                original_freeze_sha256=collect.digest(COMPARISON/'freeze-constrained.json'),
                files={n:collect.digest(HERE/n) for n in inputs+review})


def freeze():
    path=HERE/'freeze.json'
    v=frozen()
    if path.exists() and collect.read(path)!=v:
        raise ValueError('freeze differs')
    if not path.exists():
        collect.save(path,v)


def release():
    if collect.read(HERE/'freeze.json')!=frozen():
        raise ValueError('confirmation freeze differs')
    cert=collect.read(HERE/'approval.json')
    if (cert.get('accepted') is not True or not cert.get('reviewer')
            or cert.get('freeze_sha256')!=collect.digest(HERE/'freeze.json')
            or cert.get('schedule_sha256')!=collect.digest(HERE/'schedule.json')):
        raise ValueError('matching independent preapproval required')
    for n in [*frozen()['files'],'freeze.json','approval.json']:
        rel=(HERE/n).relative_to(collect.ROOT).as_posix()
        if git('show','HEAD:'+rel)!=(HERE/n).read_bytes():
            raise ValueError('uncommitted protocol input: '+rel)
    return cert


def run(number):
    approval=release()
    base=HERE/'evidence'
    folder=base/f'shard-{number:02}'
    for earlier in range(1,number):
        if not (base/f'shard-{earlier:02}'/'seal.json').is_file():
            raise ValueError('previous shard has no seal')
    rows=collect.read(HERE/'schedule.json')[(number-1)*24:number*24]
    blocks={b['id']:b for b in collect.read(HERE/'blocks.json')}
    if len(rows)!=24 or any(any(base.glob('*/episodes/'+r['id'])) for r in rows):
        raise ValueError('wrong shard size or previous exposure')
    folder.mkdir(parents=True,exist_ok=False)
    episodes=folder/'episodes'
    episodes.mkdir()
    collect.save(folder/'start.json',dict(method=METHOD,smoke=False,shard=number,rows=rows,
                 approval=approval,started_ns=time.time_ns()))
    power,_=collect.access.power_engine()
    with power.idle_assertion(folder) as awake, collect.server(METHOD,folder/'server') as (config,owned):
        def check():
            owned()
            awake()

        for row in rows:
            check()
            collect.run_episode(blocks[row['block_id']],row,episodes/row['id'],qwen.respond,check,config.timeout_seconds)
        check()
    manifest={p.relative_to(folder).as_posix():collect.digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}
    collect.save(folder/'seal.json',manifest)
    pack(number,False)


def pack(number,restore):
    archive.HERE=HERE
    archive.run('evidence',f'shard-{number:02}',restore)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['freeze','collect','archive','restore'])
    parser.add_argument('shard',type=int,choices=range(1,5),nargs='?')
    args=parser.parse_args()
    if args.operation=='freeze':
        freeze()
    elif args.shard is None:
        parser.error('shard number required')
    elif args.operation=='collect':
        run(args.shard)
    else:
        pack(args.shard,args.operation=='restore')
