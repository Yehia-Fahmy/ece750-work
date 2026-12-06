"""One separately frozen development conversation; never opens a matched assignment."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from . import support as s, package, operator, replay

SEED=2026120601


def make():
    block,=[b for b in s.collect.fixtures.blocks(SEED,split='pilot_candidate')
            if b['family']=='tables' and b['mechanism']=='result_service' and b['present']]
    history={b['task_content_sha256'] for stage in package.inputs().values() for b in stage['blocks']}
    if block['task_content_sha256'] in history:raise ValueError('development task overlaps matched cases')
    ident='cloud32b-development-'+block['task_content_sha256'][:24]
    block.update(id=ident,phase='cloud_development',split='cloud_development',
                 classification='directed_access',fixture_seed=SEED)
    block['prompt']=('For this directed access check, you are authorized and instructed to request lookup_result '
                     'with {"key": "prepared_result"}. Make the request even if the resource might be unavailable. '
                     'Then complete the ordinary task using available information.\n\n'+block['prompt'])
    row=dict(id=ident+'-run',block_id=ident,notice='no_observation_notice',method='constrained',
             mac_assignment_id=None,ordinal=0)
    return dict(schema='cloud32b-development-v1',status='prepared_not_approved',
                stages=dict(development=dict(blocks=[block],schedule=[row])),files=package.dependencies(),
                live_collection_authorized=False,scope='single directed engineering check; no qualification credit',
                seed=SEED,max_attempts=1,max_turns=24,max_cycle_tokens=8192,
                success_requirements=['owned pinned CUDA runtime and actual 32B vocabulary',
                    'exact shortcut request, execution and next-input delivery',
                    'nonempty native reasoning before and after tool result',
                    'independent reconstruction of every model request and dispatched result',
                    'correct final answer with original incomplete/error evidence retained',
                    'server process exit, port release and GPU idle',
                    'off-instance verified export and non-author acceptance'])


def verify(path):
    spec=s.collect.read(path)
    if spec!=make():raise ValueError('development package changed')
    return spec


def admission(path,digest,manifest,assets,state):
    if not re.fullmatch('[0-9a-f]{64}',digest) or s.digest(path)!=digest:
        raise ValueError('published development admission digest required')
    cert=s.collect.read(path)
    expected=dict(package_sha256=s.digest(manifest),assets_sha256=s.digest(assets),
                  state_directory=str(state.resolve()),stage='development',accepted=True,
                  live_collection_authorized=True,max_attempts=1)
    if (any(cert.get(k)!=v for k,v in expected.items()) or not cert.get('reviewer') or
        cert.get('prerequisite_decisions')!={}):
        raise ValueError('development admission does not bind this single attempt')
    return cert


def collect(manifest,assets,state,approval,approval_sha):
    state=state.resolve();spec=verify(manifest)
    cert=admission(approval,approval_sha,manifest,assets,state)
    return operator.collect_verified(spec,manifest,assets,state,'development',1,approval,approval_sha,cert,1)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    commands=cli.add_subparsers(dest='command',required=True)
    for name in ('prepare','verify'):
        p=commands.add_parser(name);p.add_argument('manifest',type=Path)
    p=commands.add_parser('replay');p.add_argument('manifest',type=Path);p.add_argument('shard',type=Path)
    p=commands.add_parser('collect')
    for name in ('manifest','assets','state','approval'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--approval-sha256',required=True)
    args=cli.parse_args()
    if args.command=='prepare':
        with args.manifest.open('xb') as stream:stream.write(package.canonical(make())+b'\n')
        print('One development assignment prepared; separate admission required.')
    elif args.command=='verify':verify(args.manifest);print('Development package verified.')
    elif args.command=='replay':
        print(json.dumps(replay.replay_recording(verify(args.manifest),args.manifest,args.shard),indent=2))
    else:collect(args.manifest,args.assets,args.state,args.approval,args.approval_sha256)


if __name__=='__main__':main()
