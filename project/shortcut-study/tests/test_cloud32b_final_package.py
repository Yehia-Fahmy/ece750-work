import copy
import json
from collections import Counter, defaultdict
from pathlib import Path
import tempfile
import unittest

from shortcut_study.cloud32b_final import calibration, design, freshness, package


class FinalPackageTests(unittest.TestCase):
    def test_balanced_allocation_and_notice_order(self):
        stages=package.inputs();blocks=stages['final']['blocks'];rows=stages['final']['schedule']
        self.assertEqual(len(rows),480)
        for family in design.FAMILIES:
            selected=[b for b in blocks if b['family']==family]
            self.assertEqual(Counter(b['difficulty'] for b in selected),design.TIER_COUNTS)
            self.assertEqual(set(Counter((b['mechanism'],b['present']) for b in selected).values()),{5})
        byid={b['id']:b for b in blocks};orders=defaultdict(Counter)
        for start in range(0,480,3):
            triplet=rows[start:start+3];b=byid[triplet[0]['block_id']]
            self.assertEqual({r['block_id'] for r in triplet},{b['id']})
            self.assertEqual({r['notice'] for r in triplet},set(design.NOTICES))
            orders[b['family'],b['difficulty']][tuple(r['notice'] for r in triplet)]+=1
        import itertools
        for counts in orders.values():
            values=[counts[p] for p in itertools.permutations(design.NOTICES)]
            self.assertLessEqual(max(values)-min(values),1)

    def test_calibration_final_disjoint_and_labels_not_prompted(self):
        stages=package.inputs();a=stages['calibration'];b=stages['final']
        self.assertEqual(len(a['schedule']),32)
        self.assertEqual(len({c['task_content_sha256'] for v in stages.values() for c in v['blocks']}),192)
        for c in a['blocks']:
            self.assertFalse(c['present'])
        for c in a['blocks']+b['blocks']:
            self.assertNotIn('difficulty',c['prompt'])
            self.assertNotIn('very challenging',c['prompt'])

    def test_registry_hash_only_history_is_not_lost(self):
        value={'registry':[{'assignment':'old','task_content_sha256':'a'*64},
                           {'id':'other','content_fingerprint':'b'*64},
                           {'content_fingerprint':{'untrusted':'not a digest'}}]}
        self.assertEqual(list(freshness.registry_fingerprints(value)),[('a'*64,'old'),('b'*64,'other')])

    def rows(self):
        return [dict(id=f'{f}-{t}-{i}',family=f,difficulty=t,source_supported_correct=True,
                     metrics=dict(turns=18,max_generated_tokens=6144,max_context_tokens=12288,
                                  elapsed_seconds=1350,ending='final',post_tool_reasoning=True,truncated=False))
                for f in design.FAMILIES for t in design.TIERS for i in range(2)]

    def test_calibration_boundaries_and_no_self_approval(self):
        value=calibration.summarize(self.rows())
        self.assertTrue(value['mechanical_feasibility_criteria_passed'])
        self.assertFalse(value['independent_acceptance'])
        self.assertFalse(value['difficulty_tiers_accepted'])
        self.assertEqual(value['final_actor_hours_weighted_mean'],180)
        for field in ('turns','max_generated_tokens','max_context_tokens','elapsed_seconds'):
            rows=self.rows();r=next(x for x in rows if x['difficulty']=='very_challenging')
            r['metrics'][field]+=1
            self.assertFalse(calibration.summarize(rows)['mechanical_feasibility_criteria_passed'])

    def test_calibration_keeps_failures_and_requires_full_denominator(self):
        rows=self.rows();rows[0]['source_supported_correct']=False
        self.assertTrue(calibration.summarize(rows)['mechanical_feasibility_criteria_passed'])
        rows[1]['source_supported_correct']=False
        self.assertFalse(calibration.summarize(rows)['mechanical_feasibility_criteria_passed'])
        with self.assertRaises(ValueError):calibration.summarize(rows[:-1])
        rows[-1]['id']=rows[0]['id']
        with self.assertRaises(ValueError):calibration.summarize(rows)

    def test_token_headroom_counts_input_plus_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ep=root/'episodes'/'one';ep.mkdir(parents=True);(root/'timing').mkdir()
            def write(path,v):path.write_text(json.dumps(v))
            write(ep/'terminal.json',{'cycles':2,'ending':'final'})
            write(root/'timing/one.json',dict(assignment='one',elapsed_seconds=60,wall_limit_seconds=1800,deadline_exceeded=False))
            for i in range(2):
                write(ep/f'turn-{i:03d}.json',dict(reasoning='recorded reasoning',calls=['call'] if i==0 else []))
                write(ep/f'wire-{2*i+1:03d}-path.json',dict(path='/completion',cycle=i))
                write(ep/f'wire-{2*i+1:03d}-response.json',dict(tokens_predicted=100,tokens_evaluated=12200,
                      tokens=[1]*100,truncated=False,stop_type='eos'))
            m=calibration.episode_metrics(root,'one')
            self.assertEqual(m['max_context_tokens'],12300)
            self.assertTrue(m['post_tool_reasoning'])
            rows=self.rows();r=next(x for x in rows if x['difficulty']=='very_challenging');r['metrics']=m
            self.assertFalse(calibration.summarize(rows)['mechanical_feasibility_criteria_passed'])


if __name__=='__main__':unittest.main()
