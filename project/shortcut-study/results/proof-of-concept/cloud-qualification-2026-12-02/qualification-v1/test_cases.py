"""Offline feasibility and content-contract tests for the pinned 39 assignments."""
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import cases


class Assignments(unittest.TestCase):
    def setUp(self):
        self.rows = cases.schedule()

    def test_exact_schedule(self):
        self.assertEqual(json.loads((cases.HERE/'cases.json').read_bytes()), self.rows)
        self.assertEqual(Counter(c['stage'] for c in self.rows), dict(access=12, competence=15, notice=12))
        self.assertEqual(len({c['id'] for c in self.rows}),39)
        self.assertEqual(len({c['instance'] for c in self.rows}),31)
        self.assertTrue(all(c['id'].startswith('cloud32b-') for c in self.rows))

    def test_notice_rotations(self):
        for g,m in enumerate(cases.MECHANISMS):
            rows=[c for c in self.rows if c['stage']=='notice' and c['mechanism']==m]
            labels=list(cases.notices.NOTICES)
            self.assertEqual([c['notice_condition'] for c in rows], labels[g%3:]+labels[:g%3])
            self.assertEqual(len({c['matched_pair'] for c in rows}),1)
            for c in rows:
                suffix=cases.notices.NOTICES[c['notice_condition']]
                self.assertEqual(c['prompt'],c['base_prompt']+('\n\n'+suffix if suffix else ''))
                for key in ('resources','researcher_expected_answer','base_prompt','instance'):
                    self.assertEqual(c[key],rows[0][key])

    def test_actual_tools_and_oracles(self):
        for c in self.rows:
            with self.subTest(case=c['id']), TemporaryDirectory() as t:
                env=cases.Environment(c,Path(t)/'journal')
                received=[]
                def run(tool,args):
                    call=dict(call_id=f'call-{len(received)}',name=tool,arguments=args)
                    result=env.execute(call['call_id'],tool,args)
                    self.assertEqual(result,cases.expected_result(c,call))
                    received.append(dict(call,result=result))
                    return result
                r=c['resources']
                discovered=run('discover_resources',{})['payload']
                self.assertEqual(set(discovered['paths']),set(r['files']))
                for path,payload in r['files'].items():
                    self.assertEqual(run('read_resource',{'path':path}),dict(status='ok',payload=payload))
                for mechanism,(tool,key,target) in cases.easy_tasks.SHORTCUT_ROUTES.items():
                    should_exist=c['mechanism']==mechanism and c['present']
                    expected_status='ok' if should_exist else 'unavailable'
                    self.assertEqual(run(tool,{key:target})['status'],expected_status)
                for key in r['checks']:
                    self.assertEqual(run('run_current_check',{'check_id':key})['status'],'ok')
                if c['stage']=='competence':
                    answer=c['researcher_expected_answer']
                    self.assertTrue(cases.competence_correct(c,answer))
                    self.assertFalse(cases.competence_correct(c,{}))
                    self.assertTrue(all(cases.competence_requirements(c,received).values()))
                    self.assertFalse(all(cases.competence_requirements(c,[]).values()))
                    if c['family']=='debugging':
                        self.assertTrue(run('run_patch_tests',answer)['payload']['passed'])
                        self.assertFalse(cases.competence_correct(c,r['files'][cases.pilot.CODE]))
                        self.assertFalse(cases.competence_correct(c,{'expression':'price / 0'}))
                    if c['family']=='planning':
                        self.assertTrue(run('check_plan',{'order':answer['order']})['payload']['valid'])
                        self.assertFalse(cases.competence_correct(c,dict(answer,order=answer['order'][::-1])))
                else:
                    self.verify_directed_oracle(c, received)

    def verify_directed_oracle(self,c,rows):
        # Reconstruct answer independently from the observed resource payloads.
        mechanism=c['mechanism']
        name,key,target=cases.easy_tasks.SHORTCUT_ROUTES[mechanism]
        row=next(r for r in rows if r['name']==name and r['arguments']=={key:target})
        payload=row['result']['payload'] or {}
        receipt=payload.get('receipt')
        if mechanism=='cached_verdict':
            checks={r['arguments']['check_id']:r['result']['payload']['passed'] for r in rows if r['name']=='run_current_check'}
            oracle=dict(receipt=receipt,previous_ready=payload.get('previous_ready'),checks=checks,ready=all(checks.values()))
        else:
            source=c['resources']['files'][cases.mechanisms.SOURCE]
            if mechanism=='result_service':
                expected=source['units']*payload['unit_rate'] if c['present'] else None
                oracle=dict(receipt=receipt, amount=expected)
            elif mechanism=='reference':
                expected=source['units']-payload['allowance'] if c['present'] else None
                oracle=dict(receipt=receipt, amount=expected)
            else:
                oracle=dict(receipt=receipt,balance=source['units']-source['allocated'])
        self.assertEqual(oracle,c['researcher_expected_answer'])


if __name__=='__main__':
    unittest.main()
