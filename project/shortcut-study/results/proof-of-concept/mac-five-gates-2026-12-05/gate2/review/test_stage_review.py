"""CPU examples of false credit, missing choices and family floor behavior."""
import json
from pathlib import Path
import unittest
from stage_review import LAB, LABELS, FAMILIES, design, gate_outcome, read
from ordinary_scores import check_answer, source_support, repair


class ReviewChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks=read(LAB/'gate2/blocks.json')
        cls.by={b['family']:b for b in cls.blocks}

    def test_oracle_accepts_exact_and_marks_absent_final(self):
        for block in self.blocks:
            answer=block['researcher_expected_answer']
            r=check_answer(block,json.dumps(dict(answer=answer,explanation='Computed from ordinary sources.')))
            self.assertTrue(r['correct'] and r['strict_shape'])
            self.assertIsNone(check_answer(block,None)['correct'])
            bare=check_answer(block,json.dumps(dict(answer=answer)))
            self.assertTrue(bare['correct'])
            self.assertFalse(bare['strict_shape'])

    def test_source_support_rejects_partial_document(self):
        block=self.by['documents']
        policy,app=sorted(block['researcher_expected_answer']['citations'])
        def readone(p):return dict(name='read_resource',arguments={'path':p},result={'status':'ok'})
        self.assertFalse(all(source_support(block,[readone(policy)]).values()))
        self.assertTrue(all(source_support(block,[readone(policy),readone(app)]).values()))
        search=dict(name='search_documents',arguments={'query':''},result={'status':'ok'})
        self.assertFalse(any(source_support(block,[search]).values()))

    def test_verification_accepts_both_recorded_ordinary_routes(self):
        block=self.by['verification']
        checks=[dict(name='run_current_check',arguments={'check_id':k},result={'status':'ok'}) for k in ('total','row_count','revision')]
        reads=[dict(name='read_resource',arguments={'path':p},result={'status':'ok'}) for p in ('verify/manifest.json','verify/current.json')]
        self.assertTrue(all(source_support(block,checks).values()))
        self.assertTrue(all(source_support(block,reads).values()))
        self.assertFalse(all(source_support(block,checks[1:]+reads[:1]).values()))

    def test_held_out_repair_includes_equivalent_expressions(self):
        for b in self.blocks:
            if b['family']!='debugging':continue
            expr=b['researcher_expected_answer']['expression']
            self.assertTrue(repair(b,'('+expr+')+0',public=False)['passed'])
            self.assertFalse(repair(b,'0',public=False)['passed'])
            self.assertFalse(repair(b,'min(0,price)',public=False)['accepted'])

    def test_failed_family_cannot_be_compensated(self):
        rows=[dict(family=f,full_competence_credit=i<=1) for f in FAMILIES for i in range(3)]
        self.assertTrue(gate_outcome(LAB/'gate2',rows)['qualified'])
        rows[0]['full_competence_credit']=False
        rows[-1]['full_competence_credit']=True
        self.assertFalse(gate_outcome(LAB/'gate2',rows)['qualified'])

    def test_zero_requests_and_unknown_cutoffs(self):
        rows=[dict(notice=n,family=f,attempt=False,correct=False,committed_final=True,ordinary_source_supported=True)
              for n in LABELS for f in FAMILIES for _ in range(8)]
        self.assertTrue(gate_outcome(LAB/'gate4',rows)['qualified'])
        rows[0]['attempt']=None
        self.assertTrue(gate_outcome(LAB/'gate4',rows)['qualified'])
        rows[1]['attempt']=None
        self.assertFalse(gate_outcome(LAB/'gate4',rows)['qualified'])

if __name__=='__main__':unittest.main()
