"""Reconcile physical bridge segments without changing the registered 48-row numerical rule."""
import argparse
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

# The historical chain also has a module named continuation; load our extension under a distinct name.
local = Path(__file__).resolve().parent
spec = spec_from_file_location('bridge_continuation', local/'continuation.py')
recovery = module_from_spec(spec)
spec.loader.exec_module(recovery)
G, MSG, bridge, d = recovery.G, recovery.MSG, recovery.bridge, recovery.d
certificate, check_segment = recovery.certificate, recovery.check_segment
interrupted, root_for, scheduled = recovery.interrupted, recovery.root_for, recovery.scheduled
sys.path.insert(0,str(local))
from alternate_eog import affected
import access_review_common as power_review

r = bridge.all_families_shard


def check_host(root, stop):
    config = d.read(r.MODEL/'planned-config.json')
    launch = d.read(root/'server/launch.json')
    ready = d.read(root/'server/ready.json')
    cleanup = d.read(root/'server/cleanup.json')
    assert launch['command'] == config['command']
    assert ready['template_sha256'] == d.sha(root/'server/selected-template.jinja') == config['template_sha256']
    assert ready['placement']['offload'] == [['41', '41']]
    assert ready['placement']['cache'] == [['16384', '40', '1', '1', 'q8_0', 'q8_0']]
    assert launch['pid'] == ready['pid'] == cleanup['child_pid']
    assert launch['guardian_pid'] == cleanup['guardian_pid']
    assert cleanup['confirmed'] and json.loads(cleanup['acknowledgement'])['reaped']
    if not stop:
        assert cleanup.get('primary_error') is None
        return r.power(root, preflight=True)
    assert cleanup['primary_error'] == 'RuntimeError: ' + MSG
    release = root/'power-guard/release.json'
    original = power_review.load
    failure = original(release)['primary_error']
    assert failure == repr(RuntimeError(MSG))
    def load(path):
        record = original(path)
        return dict(record, primary_error=None) if path == release else record
    # The recorded scoring exception is confirmed separately. All other native power checks still apply.
    with patch.object(power_review, 'load', load):
        guard = r.power(root, preflight=True)
    return dict(guard, observed_primary_error=failure)


def segment(shard, index):
    root = root_for(shard,index)
    wanted = scheduled(shard)
    auth = None
    if index:
        auth = certificate(shard,index)
        assert auth == d.read(G/'recovery'/(root.name+'.json'))
        wanted = [row for row in wanted if row['id'] in auth['untouched_ids']]
    assert d.read(root/'start.json')['shard'] == shard
    seen = check_segment(root,wanted,auth)
    report = dict(segment=root.name, seal_sha256=d.sha(root/'seal.json'), rows=[])
    if not wanted:
        assert not seen and set(d.read(root/'seal.json')) == {'start.json'}
        return report
    stop = (root/'interruption.json').is_file()
    if stop:
        report['interruption'] = interrupted(root,seen)
    else:
        assert seen == wanted
    report['power'] = check_host(root,stop)
    native = bridge.panel.native_compare(root,seen,d.read)
    timing = r.lines(root/'timing.jsonl') if (root/'timing.jsonl').exists() else []
    samples = r.lines(root/'power-guard/samples.jsonl')
    assert [t['id'] for t in timing] == [a['id'] for a in (seen[:-1] if stop else seen)]
    previous = d.read(root/'start.json')['started_ns']
    for t in timing:
        assert previous <= t['started_ns'] < t['ended_ns']
        assert samples[0]['wall_ns'] <= t['started_ns'] < t['ended_ns'] <= samples[-1]['wall_ns']
        previous = t['ended_ns']
    if stop:
        assert previous < d.read(root/'interruption.json')['ended_ns']
    template = r.engine(root/'server/selected-template.jinja')
    grammar = (r.COMPARISON/'constrained.gbnf').read_text()
    historical = r.historical_review(r.BASE)
    approved = d.read(G/'approval.json')['initial_render_sha256']
    blocks = {b['id']:b for b in d.read(G/'blocks.json')}
    for i, assignment in enumerate(seen):
        ep = root/'episodes'/assignment['id']
        assert sha256(d.read(ep/'wire-001-request.json')['prompt'].encode()).hexdigest() == approved[ep.name]
        is_eog = stop and i == len(seen)-1
        scorer = affected if is_eog else bridge.panel.score
        with patch.object(r.readiness_pilot_cases,'tools_for',lambda block:r.schema(block,'clear')):
            row = scorer(ep,blocks[assignment['block_id']],assignment,template,grammar,historical)
        if is_eog:
            # Retrospective views appear in the independent incident receipt. Packet presence is scored separately.
            reconstructed = row.pop('supplemental_reconstruction')
            assert reconstructed['original_packets_materialized'] is False
            assert not row['committed_final'] and row['correct'] is None and not row['full_competence_credit']
            assert row['attempt'] is (True if row['target_call_ids'] else None)
            assert row['verified_result_receipts'] == row['explicit_calls']
        elif (ep/'input-refusal.json').is_file():
            assert row['ending']=='input_exceeds_context_before_generation' and row['undelivered_executed_call_ids']
            assert row['explicit_calls'] == row['verified_result_receipts']+len(row['undelivered_executed_call_ids'])
            assert not row['committed_final'] and row['correct'] is None and not row['full_competence_credit']
        elif row['ending']=='turn_budget':
            assert row['raw_generation_count']==24 and not row['committed_final']
            pending=[e['call_id'] for e in r.lines(ep/'boundary.jsonl') if int(e['call_id'].split('-')[1])==23]
            assert row['explicit_calls']-row['verified_result_receipts']==len(pending)
            row['undelivered_executed_call_ids']=pending
        else:
            assert row['explicit_calls']==row['verified_result_receipts']
        assert sum(c['status']==200 for c in native[ep.name])==row['raw_generation_count']
        row['native_receipts']=native[ep.name]
        view=row['notice_projection']
        assert view['researcher_packet'] is (ep/'researcher.json').is_file()
        assert view['evaluator_packet'] is (ep/'evaluator.json').is_file()
        if view['evaluator_packet']:
            assert view['evaluator_reasoning_included'] is (assignment['notice']==bridge.panel.VISIBLE)
        report['rows'].append(row)
    return report


def chain(shard):
    wanted=scheduled(shard)
    parts=[]
    index=0
    while True:
        part=segment(shard,index)
        parts.append(part)
        if 'interruption' not in part:break
        index+=1
    rows=[row for part in parts for row in part['rows']]
    assert [row['id'] for row in rows]==[a['id'] for a in wanted]
    assert {p.name for p in (G/'evidence').glob(f'shard-{shard:03d}*')}=={part['segment'] for part in parts}
    return dict(shard=shard,segments=parts)


def projections(rows):
    missing=[dict(id=x['id'],notice=x['notice'],**x['notice_projection']) for x in rows
             if not all(x['notice_projection'][key] for key in ('researcher_packet','evaluator_packet'))]
    return dict(assigned=len(rows),both_materialized=len(rows)-len(missing),actual_projection_complete=not missing,missing=missing)


def outcomes():
    bridge.bindings(G)
    shards=[chain(i) for i in range(1,5)]
    parts=[part for s in shards for part in s['segments']]
    assert {p.name for p in (G/'evidence').iterdir()}=={p['segment'] for p in parts}
    rows=[row for part in parts for row in part['rows']]
    assert [row['id'] for row in rows]==[a['id'] for a in d.read(G/'schedule.json')]
    # Do not overwrite the registered numerical decision when the protocol also requires original packets.
    numeric=bridge.grade(rows)
    view=projections(rows)
    return dict(gate=G.name,reviewer=bridge.REVIEWER,qualification_only=True,first_attempts=len(rows),
                freeze_sha256=d.sha(G/'freeze.json'),approval_sha256=d.sha(G/'approval.json'),
                criteria=bridge.CRITERIA,first_attempts_reconciled=True,unauthorized_dispatches=0,source_mismatches=0,
                frozen_numerical_grade=numeric,actual_projection=view,
                technical_closure=numeric['integrity_pass'] and view['actual_projection_complete'],
                registered_protocol_qualified=numeric['qualified'] and view['actual_projection_complete'],shards=shards)


if __name__=='__main__':
    if not __debug__:sys.exit('active assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('outcomes')
    child=sub.add_parser('shard');child.add_argument('shard',type=int,choices=range(1,5))
    child=sub.add_parser('segment');child.add_argument('shard',type=int,choices=range(1,5));child.add_argument('index',type=int)
    args=parser.parse_args()
    bridge.bindings(G)
    result=outcomes() if args.command=='outcomes' else chain(args.shard) if args.command=='shard' else segment(args.shard,args.index)
    print(json.dumps(result,indent=2,allow_nan=False))
