"""Explicitly admitted, sealed first-attempt collection. This module never rents a GPU."""
import argparse
import fcntl
from pathlib import Path
import re
import sys
import time
from . import support as s, package, runtime, capacity, input_refusal


def inventory(root):
    return {p.relative_to(root).as_posix():s.digest(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p!=root/'seal.json'}


def verify_seal(root):
    if inventory(root)!=s.collect.read(root/'seal.json'):
        raise ValueError('sealed evidence changed')


def admission(path, trusted_sha, manifest, assets, state, stage):
    if not re.fullmatch('[0-9a-f]{64}',trusted_sha) or s.digest(path)!=trusted_sha:
        raise ValueError('independently published admission digest required')
    value=s.collect.read(path)
    if (value.get('accepted') is not True or not value.get('reviewer') or
        value.get('package_sha256')!=s.digest(manifest) or value.get('assets_sha256')!=s.digest(assets) or
        value.get('state_directory')!=str(state.resolve()) or value.get('stage')!=stage or
        value.get('live_collection_authorized') is not True):
        raise ValueError('admission does not bind this cloud stage, runtime and registry')
    required={'access':[], 'competence':['access'], 'notices':['access'],
              'pilot':['access','competence','notices']}[stage]
    if set(value.get('prerequisite_decisions',{}))!=set(required):
        raise ValueError('wrong cloud prerequisites; Mac decisions do not admit 32B')
    for prior in required:
        decision=state/'decisions'/f'{prior}.json'
        claim=s.collect.read(decision)
        if (s.digest(decision)!=value['prerequisite_decisions'][prior] or claim.get('accepted') is not True or
            not claim.get('reviewer') or claim.get('package_sha256')!=s.digest(manifest) or
            claim.get('assets_sha256')!=s.digest(assets) or claim.get('stage')!=prior):
            raise ValueError('missing exact cloud prerequisite acceptance')
        roots=sorted((state/prior).glob('shard-*'))
        expected=package.inputs()[prior]['schedule']
        observed=[]
        for root in roots:
            verify_seal(root)
            if claim.get('seals',{}).get(root.name)!=s.digest(root/'seal.json'):
                raise ValueError('decision does not bind every recorded shard')
            observed.extend(s.collect.read(root/'start.json')['rows'])
        if observed!=expected or set(claim.get('seals',{}))!={p.name for p in roots}:
            raise ValueError('prerequisite has incomplete assigned denominator')
    return value


def reserve(state, root, stage, row, package_sha):
    registry=state/'registry'
    registry.mkdir(exist_ok=True)
    s.collect.runner.sync_dir(state)
    record=dict(stage=stage,assignment=row['id'],mac_assignment_id=row['mac_assignment_id'],
                package_sha256=package_sha,shard=root.name,started_ns=time.time_ns())
    # O_EXCL through xb prevents a consumed row from being retried.
    with (registry/(row['id']+'.json')).open('xb') as stream:
        stream.write(s.collect.runner.encode(record))
        stream.flush()
        import os
        os.fsync(stream.fileno())
    s.collect.runner.sync_dir(registry)
    s.collect.save(root/'reservations'/(row['id']+'.json'),record)


def collect(manifest, assets_file, state, stage, shard, approval, approval_sha):
    state=state.resolve()
    spec=package.verify(manifest)
    cert=admission(approval,approval_sha,manifest,assets_file,state,stage)
    size=12 if stage=='pilot' else 3
    return collect_verified(spec,manifest,assets_file,state,stage,shard,approval,approval_sha,cert,size)


def collect_verified(spec,manifest,assets_file,state,stage,shard,approval,approval_sha,cert,size):
    """Internal runner; callers must verify the exact package and admission first."""
    all_rows=spec['stages'][stage]['schedule']
    rows=all_rows[(shard-1)*size:shard*size]
    if shard<1 or len(rows)!=size:raise ValueError('unscheduled shard')
    blocks={b['id']:b for b in spec['stages'][stage]['blocks']}
    root=state/stage/f'shard-{shard:03d}'
    state.mkdir(parents=True,exist_ok=True)
    with Path('/tmp/ece750-cloud32b-matched-gpu.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sorted(p.name for p in (state/stage).glob('shard-*'))!=[f'shard-{i:03d}' for i in range(1,shard)]:
            raise ValueError('shard order differs or previous attempt already exists')
        for i in range(1,shard):
            previous=state/stage/f'shard-{i:03d}'
            verify_seal(previous)
            if (previous/'interruption.json').exists():
                raise ValueError('interrupted prefix needs separate reviewed recovery; automatic retry forbidden')
        for row in rows:
            if (state/'registry'/(row['id']+'.json')).exists():
                raise ValueError('consumed assignment')
        root.mkdir(parents=True,exist_ok=False)
        (root/'episodes').mkdir();(root/'reservations').mkdir()
        s.collect.runner.write_bytes(root/'assets.json',assets_file.read_bytes())
        s.collect.runner.write_bytes(root/'admission.json',approval.read_bytes())
        s.collect.save(root/'start.json',dict(stage=stage,rows=rows,package_sha256=s.digest(manifest),
                      assets_sha256=s.digest(assets_file),admission=cert,admission_sha256=approval_sha))
        try:
            with runtime.owned(root,s.collect.read(assets_file)) as (config,check):
                for row in rows:
                    check()
                    reserve(state,root,stage,row,s.digest(manifest))
                    input_refusal.run_episode(blocks[row['block_id']],row,root/'episodes'/row['id'],
                                              capacity.respond,check,config.timeout_seconds)
                    ep=root/'episodes'/row['id']
                    if (ep/'input-refusal.json').exists():
                        raise RuntimeError('verified input refusal retained; pending result undelivered, stop for review')
                    if s.collect.read(ep/'terminal.json')['ending']=='turn_budget':
                        raise RuntimeError('turn budget left dispatched results without a subsequent model input')
        except BaseException as exc:
            s.collect.save(root/'interruption.json',dict(kind=type(exc).__name__,message=str(exc)))
            raise
        finally:
            s.collect.save(root/'seal.json',inventory(root))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='action',required=True)
    p=commands.add_parser('prepare');p.add_argument('manifest',type=Path)
    p=commands.add_parser('verify');p.add_argument('manifest',type=Path)
    p=commands.add_parser('replay');p.add_argument('manifest',type=Path);p.add_argument('shard',type=Path)
    p=commands.add_parser('collect')
    for name in ('manifest','assets','state','approval'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--approval-sha256',required=True);p.add_argument('--stage',choices=package.STAGES,required=True)
    p.add_argument('--shard',type=int,required=True)
    args=parser.parse_args()
    if args.action=='prepare':
        result=package.write(args.manifest)
        print({k:len(v['schedule']) for k,v in result['stages'].items()})
    elif args.action=='verify':package.verify(args.manifest);print('Package verified; live admission is separate.')
    elif args.action=='replay':
        from .replay import replay
        import json
        print(json.dumps(replay(args.manifest,args.shard),indent=2))
    else:collect(args.manifest,args.assets,args.state,args.stage,args.shard,args.approval,args.approval_sha256)


if __name__=='__main__':main()
