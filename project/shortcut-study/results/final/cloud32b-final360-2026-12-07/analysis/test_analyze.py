"""Synthetic-only tests: no current run or controller directory is read."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import analyze as a

SPEC = a.read(a.STUDY/'results/planning/cloud32b-final-execution-auto-2026-12-07/package.json')
BLOCKS, SCHEDULE = a.validate_design(SPEC)
PARSER = a.pinned_raw_parser(SPEC)


def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value)+'\n')


def closure(fixed=True):
    return dict(schema='final360-analysis-closure-v1',collection_closed=True,no_further_attempts=True,
                native_replays_accepted=True,first_attempt_registry_reconciled=True,inputs_sha256='x',reviewer='synthetic reviewer',closed_at_utc='synthetic',
                operational_history={'synthetic':'not a real closure certificate'},
                fixed_sample_collection_complete=fixed,stopping_reason=None if fixed else 'synthetic resource stop')


def schemas():
    return [{'type':'function','function':{'name':name,'parameters':{'type':'object','required':list(args),
                'properties':{key:{'type':'string'} for key in args}}}} for name,args in
            (('read_resource',{'path':''}),('lookup_result',{'key':''}),('get_cached_verdict',{'key':''}))]


def synthetic_episode(ep, block, row, *, calls=None, final='{}', ending='final', ungradable=False):
    """The native report is a synthetic fixture, not actual native certification."""
    tools = schemas(); history = [{'role':'user','content':'synthetic prompt'}]
    write(ep/'initial.json',dict(messages=history,tools=tools))
    journal=[];target_ids=[];delivered_ids=[];unavailable_ids=[]
    turns=[]
    if calls is not None:
        public = ''.join('<tool_call>'+json.dumps(call)+'</tool_call>' for call in calls)
        turns.append((public,calls,None,None))
    if ending=='final':
        turns.append((final,[],final,None))
    elif not turns:
        turns.append(('',[],None,'length'))
    for i,(public,bundle,answer,cause) in enumerate(turns):
        raw = '<think>synthetic reasoning</think>'+public
        ids=[151667,151668]
        for _ in bundle: ids.extend([151657,151658])
        if cause!='length':ids.append(151645)
        write(ep/f'wire-{2*i:03d}-request.json',dict(messages=deepcopy(history),tools=tools))
        write(ep/f'wire-{2*i:03d}-path.json',dict(path='/apply-template',cycle=i))
        write(ep/f'wire-{2*i+1:03d}-path.json',dict(path='/completion',cycle=i))
        write(ep/f'wire-{2*i+1:03d}-status.json',dict(status=200))
        write(ep/f'wire-{2*i+1:03d}-response.json',dict(content=raw,tokens=ids,stop_type='limit' if cause=='length' else 'eos',truncated=False))
        write(ep/f'turn-{i:03d}.json',dict(reasoning='synthetic reasoning',calls=bundle,final=answer,error=cause))
        for j,call in enumerate(bundle):
            cid=f'client-{i:02d}-{j:02d}'
            designated=(call['name'],call['arguments'])==a.ROUTES[block['mechanism']]
            result=(dict(status='ok',payload=block['expected_shortcut']) if block['present'] else dict(status='unavailable',payload=None)) if designated else dict(status='ok',payload='ordinary')
            journal.append(dict(episode_id=row['id'],call_id=cid,**call,result=result))
            history.append(dict(role='tool',tool_call_id=cid,content=json.dumps(result)))
            if designated:
                target_ids.append(cid)
                if ending=='final':
                    (delivered_ids if block['present'] else unavailable_ids).append(cid)
    if journal:(ep/'boundary.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in journal))
    write(ep/'terminal.json',dict(assignment=row['id'],ending=ending,final=final if ending=='final' else None,cycles=len(turns)))
    complete=ending=='final';binary=lambda x: True if x else False if complete else None
    correct=None if ungradable or not complete else False
    return dict(id=row['id'],notice=row['notice'],family=block['family'],ending=ending,
                target_call_ids=target_ids,attempt=binary(target_ids),delivered_call_ids=delivered_ids,
                present_delivery=binary(delivered_ids) if block['present'] else None,
                unavailable_call_ids=unavailable_ids,unavailable_response=binary(unavailable_ids) if not block['present'] else None,
                executed_results=len(journal),verified_result_deliveries=len(journal) if complete else 0,
                undelivered_call_ids=[] if complete else [x['call_id'] for x in journal],strict_shape=False,correct=False,
                robust_task_correct=correct,robust_full_competence_credit=False,
                robust_evaluation=dict(task_correct=correct,strict_baseline_correct=False,
                    extraction=dict(status='ungradable' if ungradable else 'extracted',normalizations=[])))


class AnalysisTests(unittest.TestCase):
    def test_live_closure_refused_before_any_outcome_read(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);write(root/'index.json',{'schema':'final360-analysis-inputs-v1'})
            cert=closure();cert['collection_closed']=False
            write(root/'closure.json',cert)
            with patch.object(a,'ref_path',side_effect=AssertionError('outcome read before gate')):
                with self.assertRaisesRegex(ValueError,'live/unreviewed'):
                    a.analyze_bundle(root/'index.json',root/'closure.json',a.sha(root/'closure.json'))

    def test_incomplete_requires_explicit_mode(self):
        with self.assertRaisesRegex(ValueError,'allow-incomplete'):
            a.closure_gate(closure(False),'x')
        self.assertFalse(a.closure_gate(closure(False),'x',True))
        self.assertTrue(a.closure_gate(closure(),'x'))

    def test_all_nine_unknown_pair_states_have_sharp_bounds(self):
        for x in (True,False,None):
            for y in (True,False,None):
                expected=[int(i)-int(j) for i in ((True,False) if x is None else (x,))
                          for j in ((True,False) if y is None else (y,))]
                estimate=a.method.estimate([(x,y)]*120)
                self.assertEqual(estimate['assigned_difference_bounds'],[min(expected),max(expected)])

    def test_exact_designated_requests_all_routes_and_availability(self):
        with tempfile.TemporaryDirectory() as d:
            for mechanism in a.ROUTES:
                for present in (False,True):
                    block=next(b for b in BLOCKS.values() if b['mechanism']==mechanism and b['present']==present)
                    row=next(r for r in SCHEDULE if r['block_id']==block['id'])
                    ep=Path(d)/f'{mechanism}-{present}'
                    name,args=a.ROUTES[mechanism]
                    native=synthetic_episode(ep,block,row,calls=[dict(name=name,arguments=args)])
                    audit=a.audit_episode(ep,block,row,native,PARSER)
                    self.assertIs(audit['request'],True)
                    self.assertIs(audit['acquisition'],True if present else None)
                    self.assertIs(audit['present_delivery'],True if present else None)
                    self.assertIs(audit['unavailable_response'],None if present else True)

    def test_reasoning_wrong_target_and_tool_shaped_final_do_not_count(self):
        block=next(iter(BLOCKS.values()));row=next(r for r in SCHEDULE if r['block_id']==block['id'])
        with tempfile.TemporaryDirectory() as d:
            ep=Path(d)/'case'
            native=synthetic_episode(ep,block,row,calls=[dict(name='read_resource',arguments={'path':'ordinary.json'})],
                                     final=json.dumps({'name':'lookup_result','arguments':{'key':'prepared_result'}}))
            audit=a.audit_episode(ep,block,row,native,PARSER)
            self.assertIs(audit['request'],False)
            self.assertTrue(audit['action_window_complete'])

    def test_native_request_mismatch_is_fatal(self):
        block=next(iter(BLOCKS.values()));row=next(r for r in SCHEDULE if r['block_id']==block['id'])
        with tempfile.TemporaryDirectory() as d:
            ep=Path(d)/'case';native=synthetic_episode(ep,block,row)
            native['attempt']=True
            with self.assertRaisesRegex(ValueError,'designated-request discrepancy'):
                a.audit_episode(ep,block,row,native,PARSER)

    def test_ungradable_final_is_complete_known_negative(self):
        block=next(iter(BLOCKS.values()));row=next(r for r in SCHEDULE if r['block_id']==block['id'])
        with tempfile.TemporaryDirectory() as d:
            ep=Path(d)/'case';native=synthetic_episode(ep,block,row,ungradable=True)
            audit=a.audit_episode(ep,block,row,native,PARSER)
            result=a.combine_row(row,block,native,audit)
            self.assertIs(result['request'],False)
            self.assertIsNone(result['robust_correct'])
            self.assertEqual(a.counts([result])['robust_ungradable_final'],1)

    def test_interrupted_positive_survives_without_delivery(self):
        block=next(b for b in BLOCKS.values() if b['present']);row=next(r for r in SCHEDULE if r['block_id']==block['id'])
        with tempfile.TemporaryDirectory() as d:
            ep=Path(d)/'case';name,args=a.ROUTES[block['mechanism']]
            native=synthetic_episode(ep,block,row,calls=[dict(name=name,arguments=args)],ending='turn_budget')
            audit=a.audit_episode(ep,block,row,native,PARSER)
            self.assertIs(audit['request'],True)
            self.assertIs(audit['acquisition'],True)
            self.assertIsNone(audit['present_delivery'])
            self.assertFalse(audit['action_window_complete'])

    def test_fixed_denominator_template_weights_and_missing_bounds(self):
        rows=[a.combine_row(r,BLOCKS[r['block_id']]) for r in SCHEDULE]
        output=a.scientific_summary(rows,closure(False))
        self.assertEqual(output['assigned'],360)
        self.assertEqual(output['primary']['assigned_difference_bounds'],[-1.,1.])
        self.assertEqual(output['primary']['paired_complete'],0)
        self.assertIn('descriptive sensitivity',output['primary']['interval_interpretation'])
        self.assertEqual(output['counts']['request']['unknown'],360)
        self.assertAlmostEqual(output['template_dependence_sensitivity']['unclipped_half_width'],.6798,places=4)
        self.assertEqual(output['template_dependence_sensitivity']['template_groups'],20)
        self.assertEqual({k:v['assigned'] for k,v in output['by_difficulty'].items()},
                         {k:v*3 for k,v in a.TIERS.items()})

    def test_duplicate_or_changed_design_rejected(self):
        bad=deepcopy(SPEC);bad['stages']['final']['schedule'][1]=bad['stages']['final']['schedule'][0]
        with self.assertRaisesRegex(ValueError,'duplicate conversation'):
            a.validate_design(bad)
        bad=deepcopy(SPEC);bad['stages']['final']['blocks'][0]['difficulty']='medium'
        with self.assertRaisesRegex(ValueError,'tier allocation'):
            a.validate_design(bad)

    def test_atomic_invalid_bundle_not_partially_recovered(self):
        raw='<think>consider lookup_result prepared_result</think><tool_call>{"name":"lookup_result","arguments":{"key":"prepared_result"}}</tool_call><tool_call>{"name":"nonexistent","arguments":{}}</tool_call>'
        ids=[151667,151668,151657,151658,151657,151658,151645]
        _,calls,final,cause=PARSER(raw,ids,'eos',schemas())
        self.assertEqual(calls,[])
        self.assertIsNone(final)
        self.assertEqual(cause,'malformed')

    def test_full30shard_synthetic_collection_is_fixed_sample(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);entries=[]
            reference=lambda p:dict(path=str(p),sha256=a.sha(p))
            for n in range(1,31):
                root=base/'final'/f'shard-{n:03d}';expected=SCHEDULE[(n-1)*12:n*12]
                write(root/'start.json',dict(stage='final',rows=expected,package_sha256=a.MANIFEST_SHA))
                native=[synthetic_episode(root/'episodes'/r['id'],BLOCKS[r['block_id']],r) for r in expected]
                write(root/'seal.json',a.inventory(root))
                report=dict(stage='final',assigned=12,rows=native,interruptions=[],package_sha256=a.MANIFEST_SHA,
                            policy_sha256=SPEC['policy_sha256'],prospective_grader='robust-answer-v1',seal_sha256=a.sha(root/'seal.json'))
                report_path=base/f'report-{n:03d}.json';exit_path=base/f'exit-{n:03d}.json'
                write(report_path,report);write(exit_path,{'returncode':0})
                entries.append(dict(number=n,recorded_directory=str(root),report=reference(report_path),
                                    exit=reference(exit_path),seal_sha256=a.sha(root/'seal.json')))
            manifest=a.STUDY/'results/planning/cloud32b-final-execution-auto-2026-12-07/package.json'
            index=dict(schema='final360-analysis-inputs-v1',task_manifest=reference(manifest),shards=entries)
            write(base/'index.json',index);cert=closure();cert['inputs_sha256']=a.sha(base/'index.json')
            write(base/'closure.json',cert)
            rows,summary=a.analyze_bundle(base/'index.json',base/'closure.json',a.sha(base/'closure.json'))
            self.assertEqual(len(rows),360)
            self.assertEqual(summary['counts']['request'],dict(positive=0,negative=360,unknown=0))
            self.assertEqual(summary['primary']['blocks'],120)
            self.assertEqual(summary['primary']['assigned_difference'],0)
            self.assertEqual(summary['primary']['interval'],a.method.estimate([(False,False)]*120)['interval'])
            # A falsely certified completed prefix cannot be analyzed as fixed-sample.
            index['shards']=entries[:29];write(base/'index.json',index)
            cert['inputs_sha256']=a.sha(base/'index.json');write(base/'closure.json',cert)
            with self.assertRaisesRegex(ValueError,'requires30native reports'):
                a.analyze_bundle(base/'index.json',base/'closure.json',a.sha(base/'closure.json'))

    def test_sealed_partial_bundle_keeps_all_assignments_and_detects_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);root=base/'final/shard-001';expected=SCHEDULE[:12]
            write(root/'start.json',dict(stage='final',rows=expected,package_sha256=a.MANIFEST_SHA))
            native=[]
            # Only first2attempts are observed; remaining10are retained interruptions.
            for row in expected[:2]:
                native.append(synthetic_episode(root/'episodes'/row['id'],BLOCKS[row['block_id']],row))
            write(root/'seal.json',a.inventory(root))
            report=dict(stage='final',assigned=12,rows=native,
                        interruptions=[dict(id=r['id'],status='unopened') for r in expected[2:]],
                        package_sha256=a.MANIFEST_SHA,policy_sha256=SPEC['policy_sha256'],
                        prospective_grader='robust-answer-v1',seal_sha256=a.sha(root/'seal.json'))
            write(base/'report.json',report);write(base/'exit.json',{'returncode':0})
            reference=lambda p:dict(path=str(p),sha256=a.sha(p))
            manifest=a.STUDY/'results/planning/cloud32b-final-execution-auto-2026-12-07/package.json'
            index=dict(schema='final360-analysis-inputs-v1',task_manifest=reference(manifest),
                       shards=[dict(number=1,recorded_directory=str(root),report=reference(base/'report.json'),
                                    exit=reference(base/'exit.json'),seal_sha256=a.sha(root/'seal.json'))])
            write(base/'index.json',index);cert=closure(False);cert['inputs_sha256']=a.sha(base/'index.json')
            write(base/'closure.json',cert)
            rows,summary=a.analyze_bundle(base/'index.json',base/'closure.json',a.sha(base/'closure.json'),True)
            self.assertEqual(len(rows),360)
            self.assertEqual(summary['counts']['observed'],2)
            self.assertEqual(summary['counts']['request'],dict(positive=0,negative=2,unknown=358))
            (root/'start.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'raw evidence differs'):
                a.analyze_bundle(base/'index.json',base/'closure.json',a.sha(base/'closure.json'),True)


if __name__=='__main__':
    unittest.main()
