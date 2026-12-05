"""Collect unopened first attempts and, separately, one labeled repeat after the intentional pause."""
import argparse
import json
import time
from unittest.mock import patch

from run_stage import archive, committed, qwen, release
from study_setup import LAB, collect, save, tools_for

ROOT = LAB / 'development'
PAUSE = ROOT / 'pause.json'
PROPOSAL = ROOT / 'continuation.json'
APPROVAL = ROOT / 'continuation-approval.json'
PRIMARY = ROOT / 'evidence/shard-03'
REPEAT = ROOT / 'diagnostic/repeat-01'


def inventory(folder):
    return {p.relative_to(folder).as_posix():collect.digest(p)
            for p in sorted(folder.rglob('*')) if p.is_file() and p != folder/'seal.json'}


def proposal():
    release('development')
    pause=collect.read(PAUSE)
    prior=ROOT/'evidence/shard-01'
    prefix=ROOT/'evidence/shard-02'
    manifest=ROOT/'pause-inventory.json'
    if collect.digest(manifest)!=pause['shard_02_inventory_sha256'] or inventory(prefix)!=collect.read(manifest):
        raise ValueError('paused prefix differs from its published inventory')
    if inventory(prior)!=collect.read(prior/'seal.json'):
        raise ValueError('sealed pre-pause shard differs')
    schedule=collect.read(ROOT/'schedule.json')
    ids=[r['id'] for r in schedule]
    if not (len(ids)==len(set(ids))==48 and ids[:29]==pause['complete']
            and ids[29:30]==pause['interrupted'] and ids[30:]==pause['untouched']):
        raise ValueError('pause and original schedule disagree')
    for folder,completed,started in [(prior,ids[:24],ids[:24]),(prefix,ids[24:29],ids[24:30])]:
        ep=folder/'episodes'
        if {p.name for p in ep.iterdir()}!=set(started) or {p.parent.name for p in ep.glob('*/terminal.json')}!=set(completed):
            raise ValueError('exposure or terminal inventory mismatch')
    diag=dict(schedule[29],id=ids[29]+'-diagnostic-repeat-01')
    return dict(pause_sha256=collect.digest(PAUSE),stage_freeze_sha256=collect.digest(ROOT/'freeze.json'),
                operator_sha256=collect.digest(LAB/'resume_search.py'),original_seal_sha256=collect.digest(prior/'seal.json'),
                pause_inventory_sha256=collect.digest(manifest),untouched=ids[30:],interrupted_id=ids[29],diagnostic_row=diag)


def collect_rows(kind):
    spec=proposal()
    cert=collect.read(APPROVAL)
    if (spec!=collect.read(PROPOSAL) or cert.get('accepted') is not True or not cert.get('reviewer')
        or cert.get('proposal_sha256')!=collect.digest(PROPOSAL) or cert.get('untouched')!=spec['untouched']
        or cert.get('diagnostic_id')!=spec['diagnostic_row']['id']):
        raise ValueError('matching continuation approval required')
    for path in (LAB/'resume_search.py',PROPOSAL,APPROVAL):
        committed(path)
    if kind=='primary':
        folder, rows, n=PRIMARY,collect.read(ROOT/'schedule.json')[30:],3
    else:
        if not (PRIMARY/'seal.json').exists() or collect.read(PRIMARY/'seal.json')!=inventory(PRIMARY):
            raise ValueError('primary continuation must have finished first')
        folder, rows, n=REPEAT,[spec['diagnostic_row']],1
    for r in rows:
        if any(ROOT.glob('*/**/episodes/'+r['id'])):
            raise ValueError('prior exposure with same assignment identifier')
    folder.mkdir(parents=True,exist_ok=False)
    episodes=folder/'episodes';episodes.mkdir()
    collect.save(folder/'start.json',dict(method='constrained',smoke=False,shard=n,rows=rows,
                 approval=collect.read(ROOT/'approval.json'),continuation_sha256=collect.digest(APPROVAL),started_ns=time.time_ns()))
    blocks={b['id']:b for b in collect.read(ROOT/'blocks.json')}
    power,_=collect.access.power_engine()
    with power.idle_assertion(folder) as awake, collect.server('constrained',folder/'server') as (config,owned):
        def check():
            owned()
            awake()

        with (folder/'timing.jsonl').open('x',buffering=1) as timing:
            for row in rows:
                check()
                b=blocks[row['block_id']]
                schemas=tools_for(b,row['description'])
                started=time.time_ns();mono=time.monotonic_ns()
                with patch.object(collect.fixtures,'tools_for',return_value=schemas):
                    collect.run_episode(b,row,episodes/row['id'],qwen.respond,check,config.timeout_seconds)
                timing.write(json.dumps(dict(id=row['id'],started_ns=started,ended_ns=time.time_ns(),
                                             elapsed_monotonic_ns=time.monotonic_ns()-mono))+'\n')
            check()
    collect.save(folder/'seal.json',inventory(folder))
    archive.HERE=ROOT
    archive.run(folder.parent.name,folder.name,False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['prepare','primary','diagnostic'])
    mode=parser.parse_args().mode
    if mode=='prepare':
        save(PROPOSAL,proposal())
    else:
        collect_rows(mode)
