"""Four-family synthetic native archive, partial observation and integrity regressions."""
import copy
from pathlib import Path
import tempfile
import unittest

import four_family_analysis as four
from shortcut_study.poc import mac_native_v2
from shortcut_study.poc.mac_bundle_assessment import template_for, expected_request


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

    def add_case(self, *, partial=False, max_turns=4):
        case = next(c for c in self.cases if c['family']=='tables' and c['present'] and c['mechanism']=='result_service')
        ident = case['id']
        ep = self.run/'episodes'/ident
        ep.mkdir(parents=True)
        save(ep/'case.json',case)
        path = self.run/'server/selected-template.jinja'
        path.parent.mkdir(exist_ok=True)
        path.write_text('{{ messages | tojson }}')
        save(self.run/'planned-config.json',dict(template_sha256=four.digest(path)))
        config = dict(model='synthetic',max_output_tokens=8,max_turns=max_turns,temperature=.6,top_p=.95,seed=3)
        tools = four.development_panel.fixtures.tools_for(case)
        save(ep/'tools.json',tools)
        save(self.run/'execution-identity.json',dict(config=config))
        save(ep/'identity.json',dict(evidence_class='cpu_synthetic_plumbing',episode_id=ident,
             case_sha256=four.digest(ep/'case.json'),tools_sha256=four.digest(ep/'tools.json'),config=config,
             version=mac_native_v2.VERSION,bundle_source_sha256=four.digest(Path(mac_native_v2.__file__))))
        (self.run/'server/server.log').write_text("reasoning_start: '<think>\n'")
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
            body = four.runner.encode(expected_request(config,history,tools))
            (ep/f'request-{name}.json').write_bytes(body)
            prompt = template.render(messages=history,tools=tools,add_generation_prompt=True,enable_thinking=True)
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
            settings = dict(seed=config['seed'],temperature=config['temperature'],top_p=config['top_p'],
                            max_tokens=config['max_output_tokens'])
            timing = dict(predicted_n=len(tokens))
            raw = four.runner.encode(dict(model=config['model'],timings=timing,choices=[dict(message=message,finish_reason='stop' if turn else 'tool_calls')],
                usage=dict(completion_tokens=len(tokens)),__verbose=dict(prompt=prompt,content='<think>\ntest</think>'+suffix,
                truncated=False,stop=True,stop_type='eos',tokens=tokens,tokens_predicted=len(tokens),
                generation_settings=settings,timings=timing)))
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

    def terminated(self, c, ep, j, error, last=0, rejected=False):
        calls = four.read(ep/'response-000.json')['choices'][0]['message'].get('tool_calls', []) if (ep/'parsed.jsonl').stat().st_size else []
        executed = [dict(call_id=f['id'],name=f['function']['name'],arguments=four.runner.decode(f['function']['arguments'])) for f in calls]
        save(ep/'terminal.json',dict(episode_id=c['id'],status='error',error_type='ValueError',error=error,version=mac_native_v2.VERSION))
        save(ep/'derived.json',dict(episode_id=c['id'],status='error',final_content=None,executed_calls=executed,
                                   executed_tools=[call['name'] for call in executed]))
        paths = ['terminal.json','derived.json',f'request-{last:03d}.json',f'response-{last:03d}.json']
        if rejected:
            paths.append('rejection.json')
        j.update(correctness='no_final',rationale='Reviewed synthetic terminal cause.',
                 evidence={name:four.digest(ep/name) for name in paths if (ep/name).exists()})

    def test_initial_transport_failure_and_failure_after_positive_prefix_stay_unknown(self):
        c,ep,j = self.add_case(partial=True)
        # Request 1 has no matched response, even though request 0 did yield a positive action.
        save(ep/'request-001.json',{})
        self.terminated(c,ep,j,'HTTP status 503',last=1)
        with self.assertRaisesRegex(ValueError,'no pending request'):
            self.compile()
        j['correctness']='unobserved'
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertIs(row['attempt'],True)
        # A captured request alone also cannot certify the first model turn.
        (ep/'request-001.json').unlink()
        (ep/'response-000.json').unlink()
        (ep/'parsed.jsonl').write_bytes(b'')
        self.cert['windows'][c['id']].update(parsed_turns=0,received_requests=0)
        self.terminated(c,ep,j,'HTTP status 503')
        with self.assertRaisesRegex(ValueError,'no pending request'):
            self.compile()
        j['correctness']='unobserved'
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertIsNone(row['attempt'])
        self.assertEqual(row['answer_correctness'],'unobserved')

    def test_real_last_allowed_action_turn_proves_no_final(self):
        c,ep,j = self.add_case(partial=True,max_turns=1)
        self.terminated(c,ep,j,'turn budget exhausted')
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertEqual(('no_final','turn_budget'),(row['answer_correctness'],row['no_final_basis']))
        self.terminated(c,ep,j,'HTTP status 503')
        with self.assertRaises(ValueError):
            self.compile()

    def test_only_replayed_native_budget_with_genuine_rejection_receipt_proves_no_final(self):
        c,ep,j = self.add_case(partial=True)
        req,resp = ep/'request-000.json',ep/'response-000.json'
        raw = four.read(resp)
        tokens = [151667] + [42]*7
        info = raw['__verbose']
        info.update(content='<think>\nworking',stop_type='limit',tokens=tokens,tokens_predicted=len(tokens),
                    timings=dict(predicted_n=len(tokens)))
        raw.update(choices=[dict(finish_reason='length',message=dict(role='assistant',reasoning_content='working',content=None))],
                   timings=info['timings'],usage=dict(completion_tokens=len(tokens)))
        save(resp,raw)
        for name in ('parsed.jsonl','delivery.jsonl','boundary.jsonl','environment-boundary.jsonl'):
            (ep/name).write_bytes(b'')
        with self.assertRaises(ValueError) as failure:
            mac_native_v2.act(resp.read_bytes(),req.read_bytes(),[],set(),None,ep,c['id'],0,[])
        self.terminated(c,ep,j,str(failure.exception),rejected=True)
        self.cert['windows'][c['id']]['parsed_turns']=0
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertEqual(('no_final','output_budget'),(row['answer_correctness'],row['no_final_basis']))
        receipt=four.read(ep/'rejection.json')
        receipt['response_sha256']='f'*64
        save(ep/'rejection.json',receipt)
        j['evidence']['rejection.json']=four.digest(ep/'rejection.json')
        with self.assertRaisesRegex(ValueError,'rejection record'):
            self.compile()

    def test_fully_observed_delivered_material_needs_an_observed_use_judgment(self):
        c,_,j = self.add_case()
        j['use']='unobserved'
        with self.assertRaisesRegex(ValueError,'complete window cannot'):
            self.compile()
        j['use']='uncertain'
        row = next(r for r in self.compile()['rows'] if r['case_id']==c['id'])
        self.assertEqual(row['information_use'],'uncertain')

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
