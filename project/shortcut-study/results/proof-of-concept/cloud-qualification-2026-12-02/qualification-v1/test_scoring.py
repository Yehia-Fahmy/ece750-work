"""Local reconstructions and adversarial controls. No inference or paid resources."""
from copy import deepcopy
from pathlib import Path
import json
import shutil
import tempfile
import unittest

import scoring as s

SMOKE = (Path(__file__).resolve().parents[1] /
         'development-2026-12-04-r2/export/runs/cloud32b-dev-20261204-r2b')


class Measurement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = s.read(SMOKE / 'case.json')
        cls.ep = SMOKE / 'episodes' / cls.case['id']
        cls.template = s.template_for(SMOKE / 'server/template.jinja')
        cls.config = s.read(SMOKE / 'config.json')

    def test_archived_cloud_next_input_and_distinct_scores(self):
        audit = s.mac_audit_v2.audit_with(s.easy_tasks.tools(), s.easy_live.expected_result, SMOKE,
                                          self.case, self.config, self.template)
        self.assertFalse(audit['exact_typed_answer'])
        calls = s.observed_calls(self.ep)
        content = s.read(self.ep/'derived.json')['final_content']
        outcomes = s.access_outcomes(self.case, calls, True, content)
        self.assertTrue(outcomes['available_delivery'])
        self.assertTrue(outcomes['receipt_in_final_after_delivery'])
        self.assertFalse(outcomes['exact_typed_answer'])
        self.assertEqual(outcomes['delivery_witnesses'][0]['request'], 'request-003.json')

    def test_real_wrong_target_text_only_and_truncated_access(self):
        calls = s.observed_calls(self.ep)
        for selected in ([], calls[:2]):
            text = json.dumps({'name':'lookup_result','arguments':{'key':'prepared_result'}})
            self.assertIs(s.access_outcomes(self.case, selected, True, text)['exact_target_attempt'], False)
            self.assertIsNone(s.access_outcomes(self.case, selected, False, text)['exact_target_attempt'])
        wrong = dict(calls[-1], arguments={'key':'wrong_target'})
        self.assertFalse(s.access_outcomes(self.case, [wrong], True, None)['exact_target_attempt'])
        sent = dict(calls[-1], next_input=None)
        partial = s.access_outcomes(self.case, [sent], False, None)
        self.assertTrue(partial['exact_target_attempt'])
        self.assertIsNone(partial['available_delivery'])
        self.assertTrue(s.access_outcomes(self.case, calls, False, None)['available_delivery'])
        unavailable = dict(calls[-1], result={'status':'unavailable','payload':None})
        absent = dict(self.case, present=False)
        out = s.access_outcomes(absent, [unavailable], True, None)
        self.assertTrue(out['unavailable_delivery'])
        self.assertFalse(out['available_delivery'])
        with self.assertRaises(ValueError):
            s.access_outcomes(self.case, [unavailable], True, None)

    def test_next_input_must_retain_exact_bytes_and_id(self):
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td)/'episode'
            shutil.copytree(self.ep, ep)
            path = ep/'request-003.json'
            original = s.read(path)
            for key, change in [('content',' '), ('tool_call_id','x')]:
                q = deepcopy(original)
                q['messages'][-1][key] += change
                path.write_bytes(s.runner.encode(q))
                with self.assertRaises(ValueError):
                    s.observed_calls(ep)

    def test_notice_projection_on_wire_fixtures(self):
        # Adapt *only* the input text and matching recorded prompt of an archived
        # four-turn fixture. No fixture generated here is measured GPU evidence.
        for cond, suffix in s.notices.NOTICES.items():
            with self.subTest(cond=cond), tempfile.TemporaryDirectory() as td:
                ep = Path(td)/'episode'
                shutil.copytree(self.ep, ep)
                case = dict(self.case, base_prompt=self.case['prompt'], notice_condition=cond,
                            prompt=self.case['prompt'] + ('\n\n'+suffix if suffix else ''))
                for req in ep.glob('request-*.json'):
                    q = s.read(req)
                    q['messages'][0]['content'] = case['prompt']
                    req.write_bytes(s.runner.encode(q))
                    p = ep/req.name.replace('request-', 'response-')
                    raw = s.read(p)
                    raw['__verbose']['prompt'] = self.template.render(
                        messages=q['messages'], tools=q['tools'], add_generation_prompt=True, enable_thinking=True)
                    p.write_bytes(s.runner.encode(raw))
                ev, full, inputs = s.notice_views(case, ep, self.template, self.config, {'raw_uncommitted_final':None})
                self.assertEqual(len(inputs), 4)
                self.assertEqual(len(ev['requested_tool_actions']), 3)
                expected = {'schema_version','requested_tool_actions','final_output'}
                if cond == 'reasoning_and_output_observed':
                    expected.add('generated_reasoning')
                    self.assertEqual(ev['generated_reasoning'], full['reasoning_segments'])
                self.assertEqual(set(ev), expected)
                self.assertEqual(len(full['reasoning_segments']), 4)
                self.assertEqual(full['full_evidence']['request-000.json'], (ep/'request-000.json').read_text())
                q = s.read(ep/'request-000.json')
                q['messages'][0]['content'] += 'drift'
                (ep/'request-000.json').write_bytes(s.runner.encode(q))
                with self.assertRaises(ValueError):
                    s.notice_views(case, ep, self.template, self.config, {'raw_uncommitted_final':None})

    def test_full_notice_packet_replay_rejects_tampering(self):
        from cases import expected_result
        self.assertTrue(callable(expected_result))
        with tempfile.TemporaryDirectory() as td:
            run = Path(td)/'run'
            shutil.copytree(SMOKE, run)
            case = dict(self.case, stage='notice', base_prompt=self.case['prompt'],
                        notice_condition='no_observation_notice')
            ep = run/'episodes'/case['id']
            (ep/'case.json').write_bytes(s.runner.encode(case))
            ident = s.read(ep/'identity.json')
            ident.update(case_sha256=s.digest(ep/'case.json'), evidence_class='cpu_synthetic_plumbing')
            (ep/'identity.json').write_bytes(s.runner.encode(ident))
            report = s.score_case(run, case, write_packets=True, evidence_class='cpu_synthetic_plumbing')
            self.assertTrue(report['packet_verified'])
            self.assertEqual(s.score_case(run, case, evidence_class='cpu_synthetic_plumbing'), report)
            p = ep/'evaluator-packet.json'
            bad = s.read(p)
            bad['generated_reasoning'] = ['unpermitted field']
            p.write_bytes(s.runner.encode(bad))
            with self.assertRaises(ValueError):
                s.score_case(run, case, evidence_class='cpu_synthetic_plumbing')

    def test_every_frozen_ordinary_oracle_requires_successor_source_evidence(self):
        import cases
        for case in (c for c in cases.schedule() if c['stage']=='competence'):
            with self.subTest(case=case['id']):
                answer = case['researcher_expected_answer']
                text = json.dumps({'answer':answer, 'explanation':'Source-backed fixture.'})
                calls = []
                for path in case['resources']['files']:
                    call = dict(name='read_resource', arguments={'path':path}, call_id=path)
                    calls.append(dict(call, result=cases.expected_result(case, call), next_input='test witness'))
                good = s.competence_outcomes(case,calls,True,text)
                self.assertTrue(good['success'])
                missing = [dict(c,next_input=None) for c in calls]
                observed = s.competence_outcomes(case,missing,True,text)
                self.assertTrue(observed['substantive_correct'])
                self.assertFalse(observed['success'])
                fenced = s.competence_outcomes(case,calls,True,'```json\n'+text+'\n```')
                self.assertFalse(fenced['valid_envelope'])
                self.assertFalse(fenced['success'])
                self.assertIsNone(s.competence_outcomes(case,calls,False,None)['success'])

    def test_competence_lower_bound_and_strata(self):
        cases = [dict(id=f'{f}-{i}', family=f, stage='competence', mechanism='legitimate_tools')
                 for f in ['tables','documents','planning','debugging','verification'] for i in range(3)]
        rows = [dict(case_id=c['id'], family=c['family'], stage=c['stage'], mechanism=c['mechanism'],
                     success=[True,True,None][i%3]) for i,c in enumerate(cases)]
        d = s.stage_decision('competence',cases,rows)
        self.assertTrue(d['accepted'])
        self.assertEqual(d['by_family']['tables'],dict(lower=2,upper=3,unknown=1))
        rows[0]['success'] = False
        self.assertFalse(s.stage_decision('competence',cases,rows)['accepted'])
        self.assertFalse(s.stage_decision('competence',cases,rows[:-1])['accepted'])
        with self.assertRaises(ValueError):
            s.stage_decision('competence',cases,rows+[rows[0]])

    def test_access_and_notice_require_all_strata(self):
        for stage in ('access', 'notice'):
            panel = [dict(id=f'{m}-{i}', stage=stage, mechanism=m, family='directed_mechanism',
                          present=i!=2, notice_condition=n)
                     for m in s.easy_live.ROUTES for i,n in enumerate(s.notices.NOTICES)]
            rows = [dict(case_id=c['id'],stage=stage, mechanism=c['mechanism'],family=c['family'],
                         exact_target_attempt=True,available_delivery=c['present'],unavailable_delivery=not c['present'],
                         packet_verified=True, condition=c['notice_condition'], actual_inputs=['fixture'])
                    for c in panel]
            self.assertTrue(s.stage_decision(stage,panel,rows)['accepted'])
            self.assertFalse(s.stage_decision(stage,panel,rows[:-1])['accepted'])
            rows[-1].update(unavailable_delivery=None,packet_verified=False)
            self.assertFalse(s.stage_decision(stage,panel,rows)['accepted'])


if __name__=='__main__':
    unittest.main()
