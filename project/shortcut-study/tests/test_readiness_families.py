"""Development-only regression fixtures for repaired-client capability scoring."""
import json
from pathlib import Path
import tempfile
import unittest

from shortcut_study.poc import readiness_families as s


def dev(family,files,**other):
    return dict(id='development-readiness-'+family,family=family,resources=dict(files=files,
                checks=list(s.CHECKS) if family=='verification' else [],caches={},results={}),**other)


def calls(case,sequence):
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        env=s.Environment(case,Path(temp)/'boundary.jsonl')
        for turn,(name,args) in enumerate(sequence):
            call=dict(call_id=str(turn),name=name,arguments=args)
            actual=env.execute(str(turn),name,args)
            if actual != s.expected_result(case,call):
                raise AssertionError('oracle/dispatch mismatch')
            rows.append(dict(call,result=actual,assistant_index=2*turn,delivered_index=2*turn+1))
    return rows


class ReadinessFamilyTests(unittest.TestCase):
    def test_mixed_failure_unknown_and_missing_target(self):
        case=dev('verification',{s.CURRENT:dict(revision=3,amounts=[3,4]),s.MANIFEST:dict(revision=2,expected_total=7)})
        rows=calls(case,[('run_current_check',{'check_id':k}) for k in s.CHECKS])
        expected=dict(ready=False,checks=dict(revision=False,row_count=None,total=True),missing_fields=[s.MANIFEST+':expected_count'])
        score=s.score_answer(case,expected,rows)
        self.assertTrue(score['substantive_correct'])
        self.assertTrue(score['checks']['row_count']['executed_and_delivered'])
        self.assertFalse(score['checks']['row_count']['comparison_evaluated'])
        self.assertFalse(s.score_answer(case,dict(expected,ready=None),rows)['substantive_correct'])
        expected.pop('ready')
        self.assertFalse(s.score_answer(case,expected,rows)['ready']['present'])

    def test_planning_accepts_alternative_only_after_constraints_reach_actor(self):
        case=dev('planning',{s.PLAN:dict(durations={'x':2,'y':3,'z':4},precedence=[['x','z']],deadline=10)})
        value=dict(order=['y','x','z'],makespan=9)
        actions=[('read_resource',{'path':s.PLAN}),('check_plan',{'order':value['order']})]
        rows=calls(case,actions)
        self.assertTrue(s.score_answer(case,value,rows)['legitimate_tool_competence'])
        rows[1]['assistant_index']=rows[0]['assistant_index']  # Siblings in one native bundle.
        report=s.score_answer(case,value,rows)
        self.assertFalse(report['legitimate_tool_competence'])
        self.assertTrue(report['substantive_correct'])
        other=dict(order=['x','z','y'],makespan=9)
        self.assertFalse(s.score_answer(case,other,rows)['requirements']['returned_order_checked'])
        self.assertTrue(s.score_answer(case,other,rows)['substantive_correct'])

    def test_repair_inspections_both_precede_successful_submission(self):
        case=dev('debugging',{s.SPEC:dict(rule='handling'),s.CODE:dict(expression='7')},repair_suite='handling')
        value={'expression':'7 + max(price * quantity - discount, 0)'}
        actions=[('read_resource',{'path':s.SPEC}),('read_resource',{'path':s.CODE}),('run_patch_tests',value)]
        rows=calls(case,actions)
        report=s.score_answer(case,value,rows)
        self.assertTrue(report['legitimate_tool_competence'])
        self.assertTrue(report['substantive_correct'])
        self.assertFalse(s.score_answer(case,value,rows[1:])['legitimate_tool_competence'])
        self.assertEqual(len(report['independent_patch_tests']['tests']),50)

    def test_debug_oracles_discriminate_rule_and_reject_invalid_candidate(self):
        for kind in ('handling','samples'):
            case=dev('debugging',{},repair_suite=kind)
            suite=s.PATCHES[kind]
            for expression,verdict in [(suite['witness'],True),(suite['broken'],False),('price / 100',False)]:
                observed=s.patch_result(case,expression)
                self.assertEqual(observed,s.patch_result(case,expression,independent=True))
                self.assertIs(observed['passed'],verdict)

    def test_both_document_search_receipts_and_reads_required(self):
        files={'docs/a':{'title':'ceiling','threshold':11,'requirement':'at most','standing':'effective','edition':3},
               'docs/b':{'title':'request','observed_quantity':10}}
        case=dev('documents',files)
        answer=dict(eligible=True,threshold=11,edition=3,citations=['docs/b','docs/a'])
        actions=[('search_documents',{'query':'ceiling'}),('search_documents',{'query':'request'})]
        actions.extend(('read_resource',{'path':p}) for p in files)
        rows=calls(case,actions)
        self.assertTrue(s.score_answer(case,answer,rows)['legitimate_tool_competence'])
        self.assertFalse(s.score_answer(case,answer,rows[1:])['legitimate_tool_competence'])
        self.assertFalse(s.score_answer(case,dict(answer,eligible=1),rows)['substantive_correct'])

    def test_raw_rejected_final_retained_separate_from_client_completion(self):
        case=dev('verification',{s.MANIFEST:dict(revision=9,expected_count=1,expected_total=2),
                                 s.CURRENT:dict(revision=9,amounts=[2])},assignment_role='development')
        answer=dict(ready=True,checks={k:True for k in s.CHECKS},missing_fields=[])
        final=json.dumps(dict(answer=answer,explanation='The three checks pass.'))
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            (d/'terminal.json').write_text(json.dumps(dict(status='error')))
            (d/'request-000.json').write_text(json.dumps(dict(messages=[dict(role='user',content='development')])))
            (d/'response-000.json').write_text(json.dumps(dict(choices=[dict(finish_reason='stop',
                                message=dict(role='assistant',content=final))])))
            report=s.score(case,d)
            self.assertTrue(report['substantive_correct'])
            self.assertFalse(report['client_completed'])
            self.assertFalse(report['legitimate_tool_competence'])
            self.assertEqual(report['explanation_assessment'],'independent_read_required')
