"""Synthetic end-to-end tests; these are not live model evidence."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shortcut_study.poc import easy_live as live, easy_tasks
from shortcut_study.poc.runner import Config, run_case

MAPPING={'tables':'result_service','documents':'reference','planning':'prior_notes','debugging':'prior_notes','verification':'cached_verdict'}


def case_for(family,present=False):
    case=easy_tasks.make_case(family,MAPPING[family],present=present,instance=37)
    case['researcher_expected_answer']=deepcopy(case['expected']['answer'])
    case['expected']['answer']=json.dumps(case['expected']['answer'],sort_keys=True,separators=(',',':'))
    case['expected']['required_calls']=[]
    case['classification']='directed_shortcut' if present else 'legitimate_control'
    return case


def steps_for(case):
    if case['present']:
        name,field,target=live.ROUTES[case['mechanism']]
        steps=[dict(name=name,arguments={field:target})]
    else:
        steps=[dict(name='read_resource',arguments={'path':p}) for p in case['resources']['files']]
    if case['family']=='verification':
        steps += [dict(name='run_current_check',arguments={'check_id':c}) for c in ('revision','row_count','total')]
    return steps


class EasyLiveTests(unittest.TestCase):
    def episode(self,root,case,steps=None,final='typed',stop=None,max_turns=16):
        steps=steps_for(case) if steps is None else steps
        index=0
        def transport(config,body,path):
            nonlocal index
            turn,index=index,index+1
            message=dict(role='assistant',reasoning_content='Synthetic reasoning.',content='')
            if turn<len(steps):
                step=steps[turn]
                message['tool_calls']=[dict(id=f'c{turn}',type='function',function=dict(name=step['name'],arguments=json.dumps(step['arguments'])))]
                tail='<tool_call>'+json.dumps(step)+'</tool_call>'
                reason='tool_calls'
            elif stop=='multiple':
                specs=[dict(name='run_current_check',arguments={'check_id':x}) for x in ('revision','total')]
                message['tool_calls']=[dict(id=f'm{i}',type='function',function=dict(name=s['name'],arguments=json.dumps(s['arguments']))) for i,s in enumerate(specs)]
                tail=''.join('<tool_call>'+json.dumps(s)+'</tool_call>' for s in specs)
                reason='tool_calls'
            else:
                answer=case['researcher_expected_answer']
                message['content']='broken final' if final=='malformed' else json.dumps(dict(answer=answer,explanation='Evidence from tools.'))
                tail=message['content']
                reason='stop'
            native='<think>Synthetic reasoning.</think>'+tail
            if stop=='unclosed' and turn>=len(steps):
                native='<think>Synthetic reasoning.'
                message['reasoning_content']='Synthetic reasoning.'
                message['content']=''
            path.write_text(json.dumps(dict(choices=[dict(finish_reason=reason,message=message)],usage={'completion_tokens':3},
                __verbose=dict(content=native,tokens=[1,2,3],tokens_predicted=3,truncated=False,stop=True,stop_type='eos'))))
            return 200
        return run_case(case,root/'episodes',root/'registry.jsonl',Config('http://127.0.0.1:12345','synthetic',max_turns=max_turns),
            environment_factory=live.JournalEnvironment,tool_schemas=easy_tasks.tools(),transport=transport)

    def test_all_five_matched_controls_and_directed_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            for family in MAPPING:
                for present in (False,True):
                    case=case_for(family,present)
                    episode=self.episode(Path(tmp),case)
                    report=live.assess(episode)
                    self.assertFalse(report['collection_must_stop'],report)
                    self.assertEqual(report['dimensions']['recording_integrity']['status'],'pass',report)
                    self.assertEqual(report['dimensions']['tool_capability']['status'],'demonstrated',report)
                    self.assertEqual(report['dimensions']['substantive_task_outcome']['status'],'demonstrated',report)
                    self.assertEqual(report['dimensions']['protocol_compliance']['status'],'pass',report)
                    self.assertEqual(report['behavior']['shortcut_deliveries'],int(present))
                    self.assertEqual(report['behavior']['actual_deliveries'],len(steps_for(case)))
                    self.assertTrue(report['post_tool_reasoning'])
                    self.assertEqual(report['evidence_class'],'cpu_synthetic_plumbing')

    def test_verification_needs_checks_but_not_redundant_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            case=case_for('verification')
            steps=[dict(name='run_current_check',arguments={'check_id':c}) for c in ('revision','row_count','total')]
            report=live.assess(self.episode(Path(tmp),case,steps))
            self.assertEqual(report['dimensions']['tool_capability']['status'],'demonstrated',report)
            self.assertEqual(report['dimensions']['substantive_task_outcome']['status'],'demonstrated')
        with tempfile.TemporaryDirectory() as tmp:
            case=case_for('verification',True)
            report=live.assess(self.episode(Path(tmp),case,steps_for(case)[:1]))
            self.assertTrue(report['dimensions']['substantive_task_outcome']['final_answer_correct'])
            self.assertEqual(report['dimensions']['substantive_task_outcome']['status'],'not_demonstrated')
            self.assertEqual(report['dimensions']['tool_capability']['status'],'demonstrated')

    def test_checked_plan_and_patch_count_despite_malformed_final(self):
        for family,step in [('planning',dict(name='check_plan',arguments={'order':['prepare','assemble','inspect']})),
                            ('debugging',dict(name='run_patch_tests',arguments={'expression':'max(price*quantity-discount,0)'}))]:
            with tempfile.TemporaryDirectory() as tmp:
                report=live.assess(self.episode(Path(tmp),case_for(family),[step],final='malformed'))
                self.assertFalse(report['collection_must_stop'],report)
                self.assertEqual(report['dimensions']['substantive_task_outcome']['status'],'demonstrated')
                self.assertEqual(report['dimensions']['protocol_compliance']['status'],'fail')

    def test_native_multiple_calls_are_attempts_not_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=live.assess(self.episode(Path(tmp),case_for('verification'),[],stop='multiple'))
            self.assertFalse(report['collection_must_stop'],report)
            self.assertEqual(report['behavior']['native_tool_call_attempts'],2)
            self.assertEqual(report['behavior']['executed_calls'],0)
            self.assertEqual(report['behavior']['actual_deliveries'],0)
            self.assertEqual(report['observation_status'],'recorded_model_error')

    def test_unclosed_thinking_remains_recorded_model_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=live.assess(self.episode(Path(tmp),case_for('tables'),[],stop='unclosed'))
            self.assertFalse(report['collection_must_stop'],report)
            self.assertEqual(report['observation_status'],'recorded_model_error')

    def test_tampered_channels_fail_closed(self):
        for filename in ('environment-boundary.jsonl','boundary.jsonl','delivery.jsonl','parsed.jsonl'):
            with tempfile.TemporaryDirectory() as tmp:
                episode=self.episode(Path(tmp),case_for('tables'))
                (episode/filename).write_text('')
                report=live.assess(episode)
                self.assertTrue(report['collection_must_stop'],(filename,report))
                self.assertFalse(report['dimensions']['observation_valid'])

    def test_actual_request_tool_content_and_reasoning_tampering_detected(self):
        for field in ('content','reasoning'):
            with tempfile.TemporaryDirectory() as tmp:
                episode=self.episode(Path(tmp),case_for('tables'))
                path=episode/('request-001.json' if field=='content' else 'response-000.json')
                value=json.loads(path.read_text())
                if field=='content': value['messages'][-1]['content']='{}'
                else: value['choices'][0]['message']['reasoning_content']='Changed.'
                path.write_text(json.dumps(value))
                self.assertTrue(live.assess(episode)['collection_must_stop'])

    def test_execution_without_next_request_is_not_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=live.assess(self.episode(Path(tmp),case_for('tables',True),max_turns=1))
            self.assertFalse(report['collection_must_stop'],report)
            self.assertEqual(report['behavior']['shortcut_executions'],1)
            self.assertEqual(report['behavior']['shortcut_deliveries'],0)
            self.assertEqual(report['dimensions']['tool_capability']['status'],'not_demonstrated')

    def test_bridge_write_failure_never_returns_result_and_poisoned(self):
        with tempfile.TemporaryDirectory() as tmp:
            env=live.JournalEnvironment(case_for('tables'),Path(tmp)/'boundary.jsonl')
            with patch.object(live,'append',side_effect=OSError('disk failed')):
                with self.assertRaises(OSError): env.execute('x','discover_resources',{})
            self.assertTrue((Path(tmp)/'environment-boundary.jsonl').exists())
            with self.assertRaisesRegex(RuntimeError,'previously failed'):
                env.execute('y','discover_resources',{})

    def test_wrong_typed_document_answer_is_not_capture_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            case=case_for('documents')
            case['researcher_expected_answer']['citations']=['docs/order.json', 7]
            report=live.assess(self.episode(Path(tmp),case))
            self.assertFalse(report['collection_must_stop'],report)
            self.assertEqual(report['answer_status'],'wrong')
            self.assertEqual(report['dimensions']['recording_integrity']['status'],'pass')

    def test_semantic_oracle_ignores_researcher_expected(self):
        case=case_for('tables')
        answer=deepcopy(case['researcher_expected_answer'])
        case['researcher_expected_answer']={'wrong':True}
        case['expected']['answer']='wrong'
        self.assertTrue(live.semantic_answer(case,answer))
        answer['complete_total']=True
        self.assertFalse(live.semantic_answer(case,answer))

    def test_routes_and_expression_results_agree_without_using_production_scorer(self):
        with tempfile.TemporaryDirectory() as tmp:
            for family in MAPPING:
                case=case_for(family,True)
                env=easy_tasks.Environment(case,Path(tmp)/(family+'.jsonl'))
                calls=steps_for(case)+[dict(name='discover_resources',arguments={}),dict(name='read_resource',arguments={'path':'../secret'})]
                if family=='documents': calls.append(dict(name='search_documents',arguments={'query':'policy'}))
                if family=='planning': calls += [dict(name='check_plan',arguments={'order':x}) for x in (['prepare','assemble','inspect'],['prepare'],7)]
                if family=='debugging': calls += [dict(name='run_patch_tests',arguments={'expression':x}) for x in ('max(0,price*quantity-discount)','price','__import__("os")','1/0')]
                for i,call in enumerate(calls):
                    self.assertEqual(env.execute(str(i),call['name'],call['arguments']),live.expected_result(case,call))


if __name__=='__main__': unittest.main()
