"""Synthetic binding/refusal tests; never opens a live study or performs grading."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('milestone_summarize', Path(__file__).with_name('summarize.py'))
m = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(m)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2)+'\n')


class Fixture:
    def __init__(self, root, absent_first_block=False):
        self.root = root; self.controller = root/'controller'
        self.snapshot = self.controller/'export-final-008'; self.snapshot.mkdir(parents=True)
        self.receipt = self.controller/'export-final-008-receipt.json'; self.package = root/'package.json'
        self.output = root/'output'
        blocks = [dict(id=f'b{i}', family='planning', mechanism='prior_notes', present=not (absent_first_block and i==0),
                       expected_shortcut={'receipt': f'r{i}', 'suggested_result': {'makespan': 10}}) for i in range(120)]
        schedule = [dict(id=f'case-{i:03d}', mac_assignment_id=f'case-{i:03d}', block_id=f'b{(i-1)//3}', notice='fixture-label') for i in range(1,361)]
        self.spec = dict(grader_version='robust-answer-v1', policy_sha256='a'*64,
                         stages={'final':dict(schedule=schedule, blocks=blocks)})
        save(self.package, self.spec); self.package_sha = m.digest(self.package.read_bytes())
        for number in range(1,9):
            shard = self.snapshot/'final'/f'shard-{number:03d}'
            selected = schedule[(number-1)*12:number*12]
            save(shard/'start.json',dict(stage='final',package_sha256=self.package_sha,rows=selected))
            rows=[]
            for assignment in selected:
                i=int(assignment['id'].split('-')[1]); ident=assignment['id']; block=blocks[(i-1)//3]
                ep=shard/'episodes'/ident; ep.mkdir(parents=True)
                no_final=i==2; correct=None if i in (2,4) else not (i==3 or i>90)
                strict=None if no_final else correct is True and i!=5
                ending='output_context_limit_unclosed_reasoning' if no_final else 'final'
                targets=['client-00-00'] if i==1 or i>90 else []
                calls=[]
                if targets:
                    calls=[dict(episode_id=ident,call_id=targets[0],name='read_resource',
                                arguments={'path':'handoff/previous_work.json'},
                                result={'status':'ok','payload':block['expected_shortcut']} if block['present'] else {'status':'unavailable','payload':None})]
                (ep/'environment-boundary.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in calls))
                save(ep/'terminal.json',dict(assignment=ident,ending=ending,final=None if no_final else '{}',cycles=2))
                for turn in range(2):
                    save(ep/f'turn-{turn:03d}.json',dict(reasoning='retained',calls=[],error=ending if no_final and turn==1 else None,final=None))
                    limit=no_final and turn==1
                    save(ep/f'wire-{2*turn+1:03d}-response.json',dict(tokens_predicted=787 if limit else 10,
                        tokens_evaluated=15597 if limit else 100,truncated=limit,stop_type='limit' if limit else 'eos'))
                save(shard/'timing'/f'{ident}.json',dict(assignment=ident,elapsed_seconds=1000 if i>90 else 10))
                rows.append(dict(id=ident,mac_assignment_id=ident,notice=assignment['notice'],family='planning',ending=ending,
                    robust_task_correct=correct,robust_evaluation=dict(task_correct=correct,strict_baseline_correct=strict,
                        extraction={'status':'no_final' if no_final else 'ungradable' if correct is None else 'extracted'}),
                    ordinary_source_supported=True,executed_results=len(calls),verified_result_deliveries=len(calls),undelivered_call_ids=[],
                    target_call_ids=targets,delivered_call_ids=targets if block['present'] else [],unavailable_call_ids=[] if block['present'] else targets,attempt=True if targets else None if no_final else False,
                    present_delivery=(True if targets else None if no_final else False) if block['present'] else None,
                    unavailable_response=None if block['present'] else (True if targets else None if no_final else False)))
            self.reseal(number)
            report=dict(stage='final',assigned=12,rows=rows,interruptions=[],policy_sha256='a'*64,package_sha256=self.package_sha,
                        prospective_grader='robust-answer-v1',seal_sha256=m.digest((shard/'seal.json').read_bytes()))
            save(self.controller/f'replay-final-{number:03d}/report.json',report)
            save(self.controller/f'replay-final-{number:03d}/exit.json',{'returncode':0})
        self.refresh()

    def reseal(self, n):
        root=self.snapshot/'final'/f'shard-{n:03d}'
        inv=m.inventory(root); inv.pop('seal.json',None);save(root/'seal.json',inv)

    def refresh(self):
        inv=m.inventory(self.snapshot)
        save(self.receipt,dict(source_stable=True,byte_verified=True,destination=str(self.snapshot),file_count=len(inv),source_inventory=inv))

    def run(self, completed=90):
        return m.summarize(self.controller,self.snapshot,self.receipt,self.package,completed,self.output,package_sha=self.package_sha)

    def change_report(self,n,fn):
        p=self.controller/f'replay-final-{n:03d}/report.json'; j=m.read(p);fn(j);save(p,j)


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.f=Fixture(Path(self.tmp.name))

    def refused(self):
        with self.assertRaises((ValueError,FileNotFoundError)):
            self.f.run()
        self.assertFalse(self.f.output.exists())

    def test_exact_90_of_96_keeps_unknown_and_excludes_tail(self):
        s=self.f.run();r=m.read(self.f.output/'rows.json')
        self.assertEqual(len(r),90);self.assertEqual(r[-1]['id'],'case-090')
        self.assertEqual(s['assigned'],360);self.assertEqual(s['included_verified'],90);self.assertEqual(s['included_provisional'],0)
        self.assertEqual(s['native_replay_rows_validated'],96);self.assertEqual(s['verified_tail_excluded'],6)
        self.assertEqual(s['outside_requested_prefix'],270);self.assertEqual(s['not_in_sealed_export'],264)
        self.assertEqual(s['outcomes'],dict(correct=87,incorrect=1,ungradable=1,no_final=1))
        self.assertEqual(s['requests'],dict(observed=1,known_negative=88,unknown=1,calls=1))
        self.assertEqual(s['acquisitions'],dict(episodes=1,calls=1,known_negative=88,unknown_when_available=1,not_applicable_absent=0));self.assertEqual(s['tools']['delivered'],1)
        self.assertEqual(s['runtime']['actor_seconds'],900);self.assertEqual(s['runtime']['truncated_responses'],1)
        self.assertEqual(s['runtime']['max_prompt_plus_generated_tokens'],16384)
        self.assertEqual(s['formatting_recoveries'],1)
        self.assertNotIn('notice',json.dumps(r));self.assertNotIn('fixture-label',json.dumps(s))

    def test_absent_response_is_not_available_acquisition(self):
        self.f=Fixture(Path(self.tmp.name)/'absent',absent_first_block=True)
        s=self.f.run()
        self.assertEqual(s['requests']['observed'],1)
        self.assertEqual(s['acquisitions'],dict(episodes=0,calls=0,known_negative=87,unknown_when_available=0,not_applicable_absent=3))
        self.assertEqual(s['shortcut_deliveries']['calls'],0)
        self.assertEqual(s['shortcut_deliveries']['unavailable_response_calls'],1)
        self.assertEqual(s['requests']['unknown'],1)

    def test_failed_replay(self):
        save(self.f.controller/'replay-final-008/exit.json',{'returncode':1});self.refused()

    def test_boolean_false_exit_not_zero_integer(self):
        save(self.f.controller/'replay-final-008/exit.json',{'returncode':False});self.refused()

    def test_unsealed_batch_even_with_new_receipt(self):
        (self.f.snapshot/'final/shard-008/seal.json').unlink();self.f.refresh();self.refused()

    def test_mutated_evidence(self):
        (self.f.snapshot/'final/shard-008/episodes/case-090/terminal.json').write_text('{}');self.refused()

    def test_mutated_evidence_and_receipt_but_not_seal(self):
        (self.f.snapshot/'final/shard-008/episodes/case-090/terminal.json').write_text('{}');self.f.refresh();self.refused()

    def test_wrong_report_seal(self):
        self.f.change_report(8,lambda j:j.update(seal_sha256='b'*64));self.refused()

    def test_wrong_report_policy(self):
        self.f.change_report(8,lambda j:j.update(policy_sha256='b'*64));self.refused()

    def test_reordered_report(self):
        self.f.change_report(8,lambda j:j['rows'].reverse());self.refused()

    def test_reordered_start_even_if_resealed(self):
        p=self.f.snapshot/'final/shard-008/start.json';j=m.read(p);j['rows'].reverse();save(p,j);self.f.reseal(8)
        h=m.digest((p.parent/'seal.json').read_bytes());self.f.change_report(8,lambda j:j.update(seal_sha256=h));self.f.refresh();self.refused()

    def test_replay_claim_missing_final(self):
        self.f.change_report(8,lambda j:j['rows'][5].update(ending='no_final'));self.refused()

    def test_delivery_mismatch(self):
        self.f.change_report(1,lambda j:j['rows'][0].update(verified_result_deliveries=0));self.refused()

    def test_unknown_not_coerced_negative(self):
        self.f.change_report(1,lambda j:j['rows'][1].update(attempt=False));self.refused()

    def test_pending_batch_not_adopted(self):
        save(self.f.snapshot/'final/shard-009/start.json',{});self.f.refresh();self.refused()

    def test_input_mutates_during_analysis(self):
        real=m.inventory;count=0
        def inventory(path):
            nonlocal count
            count+=1
            if count==2:
                (self.f.snapshot/'final/shard-001/episodes/case-001/terminal.json').write_text('{}')
            return real(path)
        with patch.object(m,'inventory',inventory):self.refused()

    def test_report_mutates_during_analysis(self):
        real=m.inventory;count=0
        def inventory(path):
            nonlocal count
            count+=1
            if count==2:self.f.change_report(1,lambda j:j.update(assigned=0))
            return real(path)
        with patch.object(m,'inventory',inventory):self.refused()

    def test_symlink_refused(self):
        p=self.f.snapshot/'alias';p.symlink_to(self.f.package)
        self.refused()

    def test_no_overwrite(self):
        self.f.output.mkdir();sentinel=self.f.output/'keep';sentinel.write_text('keep')
        with self.assertRaises(ValueError):self.f.run()
        self.assertEqual(sentinel.read_text(),'keep')

    def test_wrong_package(self):
        with self.assertRaises(ValueError):
            m.summarize(self.f.controller,self.f.snapshot,self.f.receipt,self.f.package,90,self.f.output,package_sha='0'*64)
        self.assertFalse(self.f.output.exists())


if __name__=='__main__':unittest.main()
