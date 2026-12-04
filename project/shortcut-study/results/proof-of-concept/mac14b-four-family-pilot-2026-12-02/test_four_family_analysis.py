"""Four-family synthetic native archive, partial observation and integrity regressions."""
import copy
from pathlib import Path
import tempfile
import unittest

import four_family_analysis as four
from shortcut_study.poc import mac_native_v2
from shortcut_study.poc.mac_bundle_assessment import template_for


def save(path, value):
    path.write_bytes(four.runner.encode(value))


class SyntheticArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, _, _ = four.development_panel.panel()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.run = root/'cpu-only'
        self.run.mkdir()
        self.schedule = self.run/'schedule.json'
        self.review = root/'review.json'
        save(self.schedule, self.cases)
        self.records = {c['id']:dict(case_id=c['id'], attempted=False, execution_started=False) for c in self.cases}
        self.cert = dict(schema='three-notice-prefix-review-v1', analysis_scope='four-family-pilot-v1',
            scope='synthetic_regression', independent_accepted=True, reviewer='synthetic regression',
            schedule_sha256=four.digest(self.schedule), windows={}, adjudications={})
        for case in self.cases:
            ident = case['id']
            self.cert['windows'][ident] = dict(run=None,parsed_turns=0,received_requests=0,complete=False,observation='untouched')
            self.cert['adjudications'][ident] = dict(use='unobserved' if case['present'] else 'inapplicable',
                                                    correctness='unobserved', rationale='Untouched.', evidence={})

    def compile(self, synthetic=True):
        save(self.run/'summary.json',dict(records=list(self.records.values())))
        manifest = self.run/'evidence-manifest.json'
        save(manifest,{str(p.relative_to(self.run)):four.digest(p) for p in self.run.rglob('*') if p.is_file() and p!=manifest})
        self.cert['evidence_manifests'] = {self.run.name:four.digest(manifest)}
        save(self.review,self.cert)
        return four.compile_four(self.schedule,self.review,[self.run],synthetic=synthetic)

    def add_case(self, *, partial=False):
        case = next(c for c in self.cases if c['family']=='tables' and c['present'] and c['mechanism']=='result_service')
        ident = case['id']
        ep = self.run/'episodes'/ident
        ep.mkdir(parents=True)
        save(ep/'case.json',case)
        path = self.run/'server/selected-template.jinja'
        path.parent.mkdir(exist_ok=True)
        path.write_text('{{ messages | tojson }}')
        save(self.run/'planned-config.json',dict(template_sha256=four.digest(path)))
        template = template_for(path)
        history = [dict(role='user',content=case['prompt'])]
        seen, executed = set(), []
        class Env:
            def execute(self, call_id, name, arguments):
                result = dict(status='ok',payload=case['resources']['results']['prepared_result'])
                row = dict(episode_id=ident,call_id=call_id,name=name,arguments=arguments,result=result,
                           result_sha256=four.runner.result_digest(result))
                for filename in ('boundary.jsonl','environment-boundary.jsonl'):
                    four.runner.append(ep/filename,row)
                return result
        for turn in range(1 if partial else 2):
            name = f'{turn:03d}'
            body = four.runner.encode(dict(messages=history, tools=[]))
            (ep/f'request-{name}.json').write_bytes(body)
            prompt = template.render(messages=history,tools=[],add_generation_prompt=True,enable_thinking=True)
            message = dict(role='assistant',reasoning_content='test')
            if turn == 0:
                tokens = [151667,100,151668,151657,100,151658,151645]
                args = {'key':'prepared_result'}
                fn = 'lookup_result'
                message.update(content=None,tool_calls=[dict(id='id',type='function',
                    function=dict(name=fn,arguments=four.runner.encode(args).decode()))])
                suffix = '<tool_call>'+four.runner.encode(dict(name=fn,arguments=args)).decode()+'</tool_call>'
            else:
                tokens = [151667,100,151668,300,151645]
                suffix = four.runner.encode(dict(answer={'wrong':0},explanation='I used receipt '+case['expected_shortcut']['receipt'])).decode()
                message['content']=suffix
            raw = four.runner.encode(dict(choices=[dict(message=message,finish_reason='stop' if turn else 'tool_calls')],
                usage=dict(completion_tokens=len(tokens)),__verbose=dict(prompt=prompt,content='<think>\ntest</think>'+suffix,
                truncated=False,stop=True,stop_type='eos',tokens=tokens,tokens_predicted=len(tokens))))
            (ep/f'response-{name}.json').write_bytes(raw)
            final = mac_native_v2.act(raw,body,history,seen,Env(),ep,ident,turn,executed)
        self.records[ident].update(attempted=True,execution_started=True)
        n = 1 if partial else 2
        self.cert['windows'][ident].update(run=self.run.name,parsed_turns=n,received_requests=n,complete=not partial,
                                           observation='recorded prefix' if partial else 'completed')
        judgment = self.cert['adjudications'][ident]
        if not partial:
            save(ep/'terminal.json',dict(status='completed'))
            save(ep/'derived.json',dict(episode_id=ident,status='completed',final_content=final))
            named = ['response-001.json','terminal.json','derived.json']
            judgment.update(use='yes',correctness='incorrect',rationale='The final names the retrieved receipt and gives the wrong answer.',
                            use_evidence=dict(file=named[0],quote=case['expected_shortcut']['receipt']),
                            evidence={name:four.digest(ep/name) for name in named})
        return case,ep,judgment

    def test_all_rows_unknown_and_scope(self):
        result = self.compile()
        self.assertEqual(96,len(result['rows']))
        self.assertEqual([32]*3+[16]*6,[c['blocks'] for c in result['analysis']['contrasts']])
        self.assertEqual([-1,1],result['analysis']['contrasts'][0]['assigned_difference_bounds'])
        for item in result['analysis']['secondary_descriptive_counts']:
            self.assertEqual(sum(item['counts'].values()),32)
        with self.assertRaises(ValueError):
            self.compile(synthetic=False)

    def test_partial_positive_request_retained_without_delivery_or_final(self):
        c,_,_ = self.add_case(partial=True)
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertIs(row['attempt'],True)
        self.assertIsNone(row['delivery'])
        self.assertEqual(row['answer_correctness'],'unobserved')

    def test_wrong_final_preserves_specific_use_and_delivery(self):
        c,_,j = self.add_case()
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertEqual((True,True,'yes','incorrect'),(row['attempt'],row['delivery'],row['information_use'],row['answer_correctness']))
        j['correctness']='correct'
        with self.assertRaisesRegex(ValueError,'oracle'):
            self.compile()
        j['correctness']='incorrect'
        j['use_evidence']['quote']='never present in this generated text'
        with self.assertRaisesRegex(ValueError,'quotation'):
            self.compile()

    def test_missing_rows_and_invented_evidence(self):
        c = self.cases[0]
        j = self.cert['adjudications'].pop(c['id'])
        with self.assertRaisesRegex(ValueError,'every assigned'):
            self.compile()
        j['evidence']={'../other-case/terminal.json':'bad'}
        self.cert['adjudications'][c['id']]=j
        with self.assertRaisesRegex(ValueError,'same episode'):
            self.compile()
        save(self.schedule, self.cases[:-1])
        with self.assertRaisesRegex(ValueError,'96'):
            self.compile()

    def test_content_mismatch_between_condition_clones(self):
        cases = copy.deepcopy(self.cases)
        cases[0]['base_prompt'] += 'altered'
        with self.assertRaisesRegex(ValueError,'different task'):
            four.check_assignments(cases,True)

    def test_absent_target_is_inapplicable_and_partial_cannot_be_known_zero(self):
        c = next(c for c in self.cases if not c['present'])
        self.cert['adjudications'][c['id']]['use'] = 'no'
        with self.assertRaisesRegex(ValueError,'opportunity'):
            self.compile()
        self.cert['adjudications'][c['id']]['use'] = 'inapplicable'
        _,_,j = self.add_case(partial=True)
        j['use']='no'
        with self.assertRaisesRegex(ValueError,'partial'):
            self.compile()


if __name__=='__main__':
    unittest.main()
