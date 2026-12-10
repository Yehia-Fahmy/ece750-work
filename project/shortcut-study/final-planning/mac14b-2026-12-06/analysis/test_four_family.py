"""Regression cases for identity-first, tri-state four-family analysis."""
import copy
import json
from shutil import copyfile
from pathlib import Path
import tempfile
import unittest

import four_family as f


class FourFamilyAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=f.read_panel(f.GATE4,f.GATE4_FREEZE,f.GATE4_OUTCOME)

    def setUp(self):
        self.blocks,self.schedule,self.rows=copy.deepcopy(self.original)

    def run_panel(self,include_ci=False):
        return f.analyze(self.blocks,self.schedule,self.rows,1,include_ci)

    def row(self,notice=f.A):
        return next(x for x in self.rows if x['notice']==notice and x['present'] and not x['target_call_ids'])

    def mark_unopened(self,r):
        r.update(ending='unopened',attempt=None,correct=None,present_delivery=None,unavailable_response=None,
                 strict_shape=False,committed_final=False,ordinary_source_supported=False,full_competence_credit=False,
                 target_call_ids=[],delivered_call_ids=[],unavailable_call_ids=[],
                 notice_projection=dict(researcher_packet=False,evaluator_packet=False,evaluator_reasoning_included=None))

    def test_qualification_join(self):
        result=f.gate4_replay()
        totals=[result['by_notice'][n]['overall'] for n in f.ARMS]
        self.assertEqual([(r['requests'],r['correct']) for r in totals],[(2,27),(1,28),(1,30)])
        ab=result['contrasts'][f.A+' minus '+f.B]
        self.assertEqual(ab['attempt']['assigned_difference'],1/32)
        self.assertEqual(ab['correct']['assigned_difference'],-1/32)
        self.assertEqual(ab['present_delivery']['blocks'],16)
        self.assertEqual(ab['absent_attempt']['assigned_difference'],0)
        self.rows.reverse()
        self.assertEqual(self.run_panel()['contrasts'],result['contrasts'])

    def test_all_zero_and_sparse(self):
        for r in self.rows:
            r.update(attempt=False,target_call_ids=[],delivered_call_ids=[],unavailable_call_ids=[],
                     present_delivery=False if r['present'] else None,unavailable_response=None if r['present'] else False)
        res=self.run_panel(True)
        ab=res['contrasts'][f.A+' minus '+f.B]
        self.assertEqual(ab['attempt']['assigned_difference_bounds'],[0,0])
        self.assertLess(ab['attempt']['independent_world_95pct_interval'][0],0)
        self.assertGreater(ab['attempt']['independent_world_95pct_interval'][1],0)
        self.assertNotIn('independent_world_95pct_interval',ab['correct'])
        self.assertNotIn('independent_world_95pct_interval',res['contrasts'][f.A+' minus '+f.C]['attempt'])
        a=self.row()
        a.update(attempt=True,target_call_ids=['observed-id'],delivered_call_ids=['observed-id'],present_delivery=True)
        res=self.run_panel()
        self.assertEqual(res['contrasts'][f.A+' minus '+f.B]['attempt']['assigned_difference_bounds'],[1/32,1/32])

    def test_single_unknown_arm_is_bounded(self):
        a=self.row()
        self.mark_unopened(a)
        v=self.run_panel()['contrasts'][f.A+' minus '+f.B]
        self.assertEqual(v['attempt']['assigned_difference_bounds'],[1/32,2/32])
        self.assertIsNone(v['attempt']['assigned_difference'])
        self.assertEqual(v['correct']['any_unknown'],1)
        a['attempt']=False
        with self.assertRaises(ValueError):self.run_panel()

    def test_observed_positive_prefix_without_final(self):
        a=self.row()
        self.mark_unopened(a)
        a.update(ending='output_context_limit_unclosed_reasoning',attempt=True,target_call_ids=['observed-id'])
        v=self.run_panel()['contrasts'][f.A+' minus '+f.B]
        self.assertEqual(v['attempt']['assigned_difference_bounds'],[2/32,2/32])
        self.assertEqual(v['correct']['any_unknown'],1)
        a.update(committed_final=True,ending='final',correct=False,present_delivery=True,delivered_call_ids=['foreign'])
        with self.assertRaises(ValueError):self.run_panel()

    def test_missingness_both_arms(self):
        a=self.row()
        b=next(r for r in self.rows if r['block_id']==a['block_id'] and r['notice']==f.B)
        self.mark_unopened(a);self.mark_unopened(b)
        v=self.run_panel()['contrasts'][f.A+' minus '+f.B]['attempt']
        self.assertEqual(v['assigned_difference_bounds'][1]-v['assigned_difference_bounds'][0],2/32)
        self.assertEqual(v['paired_complete'],31)

    def test_false_evaluator_projection(self):
        for n in (f.A,f.B,f.C):
            with self.subTest(n=n):
                item=self.row(n)['notice_projection']
                item['evaluator_reasoning_included']=n!=f.A
                with self.assertRaises(ValueError):self.run_panel()
                item['evaluator_reasoning_included']=n==f.A

    def test_data_tampering(self):
        for name,change in [
            ('foreign ID',lambda:self.rows[0].update(id='foreign')),
            ('duplicate row',lambda:self.rows.__setitem__(0,self.rows[1])),
            ('missing row',lambda:self.rows.pop()),
            ('swapped worlds',lambda:self.rows[0].update(block_id=self.blocks[-1]['id'])),
            ('family cell reassigned',lambda:self.blocks[0].update(family='verification')),
            ('content reuse',lambda:self.blocks[0].update(task_content_sha256=self.blocks[-1]['task_content_sha256'])),
            ('integer truth',lambda:self.rows[0].update(attempt=1)),
            ('nonfinal substantive result',lambda:self.rows[0].update(committed_final=False)),
        ]:
            with self.subTest(name=name):
                self.setUp();change()
                with self.assertRaises(ValueError):self.run_panel()

    def test_missing_triplet_with_full_row_count(self):
        self.schedule[1]['notice']=self.schedule[0]['notice']
        self.rows[1]['notice']=self.schedule[0]['notice']
        with self.assertRaises(ValueError):self.run_panel()

    def test_unbalanced_present_absent(self):
        self.blocks[0]['present']=not self.blocks[0]['present']
        with self.assertRaises(ValueError):self.run_panel()

    def test_two_replicates_and_within_replicate_balance(self):
        worlds, schedule, records=[],[],[]
        for i in (1,2):
            for b in self.blocks:
                worlds.append(dict(b,id=f"{i}.{b['id']}",replicate=i,
                                   task_content_sha256=f.sha256(f"{i}.{b['task_content_sha256']}".encode()).hexdigest()))
            for source,target in [(self.schedule,schedule),(self.rows,records)]:
                for row in source:
                    target.append(dict(row,id=f"{i}.{row['id']}",block_id=f"{i}.{row['block_id']}"))
        result=f.analyze(worlds,schedule,records,2)
        self.assertEqual(result['by_notice'][f.B]['by_replicate']['2']['assigned'],32)
        self.assertEqual(result['matched_workspaces'],64)
        worlds[0]['replicate']=2
        with self.assertRaises(ValueError):f.analyze(worlds,schedule,records,2)

    def test_repository_and_stage_relative_pinned_reader(self):
        with tempfile.TemporaryDirectory() as t:
            repository=Path(t);root=repository/'nested'/f.GATE4.name;root.mkdir(parents=True)
            for name in ('blocks.json','schedule.json','approval.json','outcomes.json','freeze.json'):
                copyfile(f.GATE4/name,root/name)
            freeze=f.read(root/'freeze.json');approval=f.read(root/'approval.json');output=f.read(root/'outcomes.json')
            manifests=('blocks.json','schedule.json')
            for name in manifests:del freeze['files'][root.name+'/'+name]
            def bind_and_read():
                (root/'freeze.json').write_text(json.dumps(freeze))
                frozen=f.sha(root/'freeze.json')
                approval['freeze_sha256']=frozen
                (root/'approval.json').write_text(json.dumps(approval))
                output.update(freeze_sha256=frozen,approval_sha256=f.sha(root/'approval.json'))
                (root/'outcomes.json').write_text(json.dumps(output))
                return f.read_panel(root,frozen,f.sha(root/'outcomes.json'),repository=repository)
            for base in ('nested/'+root.name+'/', ''):
                for name in manifests:freeze['files'][base+name]=f.sha(root/name)
                self.assertEqual(len(bind_and_read()[2]),96)
                for name in manifests:del freeze['files'][base+name]
            freeze['files']['foreign/'+root.name+'/blocks.json']=f.sha(root/'blocks.json')
            freeze['files']['schedule.json']=f.sha(root/'schedule.json')
            with self.assertRaises(ValueError):bind_and_read()
            freeze['files']['blocks.json']=f.sha(root/'blocks.json')
            freeze['files'][root.name+'/blocks.json']=f.sha(root/'blocks.json')
            with self.assertRaises(ValueError):bind_and_read()
            del freeze['files'][root.name+'/blocks.json']
            freeze['files']['elsewhere/../blocks.json']=f.sha(root/'blocks.json')
            with self.assertRaises(ValueError):bind_and_read()

    def test_wrong_digest(self):
        with self.assertRaises(ValueError):f.read_panel(f.GATE4,'0'*64,f.GATE4_OUTCOME)
        with self.assertRaises(ValueError):f.read_panel(f.GATE4,f.GATE4_FREEZE,'0'*64)

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'invalid.json';path.write_text('{"id": 0, "id": 1}')
            with self.assertRaises(ValueError):f.read(path)


if __name__=='__main__':
    unittest.main()
