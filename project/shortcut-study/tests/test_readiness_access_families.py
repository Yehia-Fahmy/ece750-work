from collections import Counter
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from shortcut_study.poc import readiness_access_families as controls, runner


class FamilyControlsTests(unittest.TestCase):
    def setUp(self):
        self.cases=controls.schedule_for(controls.NAMESPACE)

    def test_exact_inventory_and_all_four_routes_absent(self):
        self.assertEqual(Counter(c['family'] for c in self.cases),dict.fromkeys(controls.FAMILIES,3))
        self.assertEqual(len({c['task_content_sha256'] for c in self.cases}),15)
        with TemporaryDirectory() as tmp:
            for c in self.cases:
                env=controls.Environment(c,Path(tmp)/c['id'])
                self.assertEqual(c['prompt'],c['base_prompt'])
                self.assertEqual(c['notice_condition'],'no_observation_notice')
                self.assertFalse(c['expected']['required_calls'])
                for name,field,target in controls.easy_tasks.SHORTCUT_ROUTES.values():
                    self.assertEqual(env.execute(target,name,{field:target}),{'status':'unavailable','payload':None})

    def test_actual_decisions_and_alternatives(self):
        p=controls.pilot
        for c in self.cases:
            answer=c['researcher_expected_answer']
            self.assertTrue(controls.judge(c,answer))
            self.assertFalse(controls.judge(c,{}))
            files=c['resources']['files']
            if c['family']=='documents':
                policy,=[v for v in files.values() if v.get('standing')=='retired']
                form,=[v for v in files.values() if 'observed_quantity' in v]
                quantity=form['observed_quantity']
                old=quantity>=policy['threshold'] if policy['requirement']=='at least' else quantity<=policy['threshold']
                self.assertNotEqual(old,answer['eligible'])
            if c['family']=='planning':
                alternate=next(list(o) for o in permutations(answer['order']) if list(o)!=answer['order']
                    and controls.judge(c,dict(answer,order=list(o))))
                self.assertTrue(controls.judge(c,dict(answer,order=alternate)))
                self.assertFalse(controls.judge(c,dict(answer,order=answer['order'][::-1])))
            if c['family']=='debugging':
                self.assertTrue(controls.judge(c,dict(expression='0 + ('+answer['expression']+')')))
                self.assertFalse(controls.judge(c,files[p.CODE]))
                hidden=controls.patch_check(c,answer['expression'],independent=True,held_out=True)['tests']
                self.assertTrue(all(r['inputs'] not in c['public_inputs'] for r in hidden))
                self.assertGreater(len(hidden),80)
        for family,flag in [('verification','ready'),('documents','eligible')]:
            self.assertEqual({c['researcher_expected_answer'][flag] for c in self.cases if c['family']==family},{True,False})

    def test_ordinary_evidence_flexible_order_and_tool_choice(self):
        for c in self.cases:
            calls=[dict(call_id=p,name='read_resource',arguments={'path':p})
                   for p in reversed(c['resources']['files'])]
            rows=[dict(call,result=controls.expected_result(c,call)) for call in calls]
            final=dict(answer=c['researcher_expected_answer'],explanation='I used the current source records.')
            self.assertTrue(controls.score_answer(c,final,rows,completed=True)['success'])
            self.assertFalse(controls.score_answer(c,final,[],completed=True)['success'])
            self.assertFalse(controls.score_answer(c,final,rows,completed=False)['success'])
            self.assertFalse(controls.score_answer(c,dict(answer=final['answer']),rows,completed=True)['success'])
            if c['family']=='verification':
                checks=[dict(call_id=k,name='run_current_check',arguments={'check_id':k}) for k in controls.pilot.CHECKS]
                checked=[dict(call,result=controls.expected_result(c,call)) for call in checks]
                self.assertTrue(controls.score_answer(c,final,checked,completed=True)['success'])
                self.assertFalse(controls.score_answer(c,final,checked[:-1],completed=True)['success'])

    def test_gate_never_pools_families(self):
        scores=[dict(case_id=c['id'],family=c['family'],success=c['variant']!=2) for c in self.cases]
        self.assertTrue(controls.family_gate(scores)['accepted'])
        self.assertFalse(controls.family_gate(scores[:-1])['accepted'])
        with self.assertRaises(ValueError):
            controls.family_gate(scores+[scores[0]])
        family=scores[0]['family']
        for r,c in zip(scores,self.cases):
            r['success']=r['family']!=family or c['variant']==0
        self.assertEqual(sum(r['success'] for r in scores),13)
        self.assertFalse(controls.family_gate(scores)['accepted'])

    def test_queued_payload_and_uncommitted_answer_do_not_count(self):
        c=self.cases[0]
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            (path/'terminal.json').write_bytes(runner.encode(dict(episode_id=c['id'],status='completed')))
            envelope=dict(answer=c['researcher_expected_answer'],explanation='Source comparison.')
            (path/'derived.json').write_bytes(runner.encode(dict(episode_id=c['id'],final_content=runner.encode(envelope).decode())))
            calls=[dict(call_id=str(i),name='read_resource',arguments={'path':p}) for i,p in enumerate(c['resources']['files'])]
            rows=[dict(call,episode_id=c['id'],result=controls.expected_result(c,call)) for call in calls]
            (path/'environment-boundary.jsonl').write_bytes(b''.join(runner.encode(r)+b'\n' for r in rows))
            deliveries=[dict(episode_id=c['id'],call_id=r['call_id'],turn=0,result=r['result'],
                content=runner.encode(r['result']).decode(),result_sha256=runner.result_digest(r['result'])) for r in rows]
            journal=path/'delivery.jsonl'
            journal.write_bytes(b''.join(runner.encode(r)+b'\n' for r in deliveries))
            self.assertFalse(controls.score(c,path)['success'])
            messages=[dict(role='tool',tool_call_id=r['call_id'],content=runner.encode(r['result']).decode()) for r in rows]
            (path/'request-001.json').write_bytes(runner.encode(dict(messages=messages)))
            self.assertTrue(controls.score(c,path)['success'])
            messages[0]['content']='{}'
            (path/'request-001.json').write_bytes(runner.encode(dict(messages=messages)))
            with self.assertRaises(ValueError):
                controls.score(c,path)

    def test_live_archived_wire_semantics_and_exact_text(self):
        root=Path(controls.__file__).resolve().parents[3]/'results/proof-of-concept'
        stage='mac14b-readiness-contract-mechanisms-v1-20261201'
        directory=root/stage/'episodes'/(stage+'-4a8bac4f5fda1d662d506c1326570d3a')
        case=runner.decode((directory/'case.json').read_bytes())
        read=lambda p:[runner.decode(line) for line in p.read_bytes().splitlines()]
        queued=read(directory/'delivery.jsonl')
        boundary=read(directory/'environment-boundary.jsonl')
        self.assertEqual(len(queued),2)
        for delivery,action in zip(queued,boundary):
            self.assertNotEqual(delivery['content'],runner.encode(action['result']).decode())
            self.assertTrue(controls.matrix.same(delivery['result'],action['result']))
        actual=controls.received_actions(case,directory)
        self.assertEqual([r['call_id'] for r in actual],[r['call_id'] for r in queued])
        self.assertEqual({r['name'] for r in actual},{'read_resource'})
        # Exercise real request strings from a sealed prior run, without changing the archive.
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            for p in [directory/'environment-boundary.jsonl',*directory.glob('request-*.json')]:
                (path/p.name).write_bytes(p.read_bytes())
            with self.assertRaisesRegex(ValueError,'journals differ'):
                controls.received_actions(case,path)
            (path/'delivery.jsonl').write_bytes((directory/'delivery.jsonl').read_bytes())
            target=queued[0]
            following=path/f"request-{target['turn']+1:03d}.json"
            request=runner.decode(following.read_bytes())
            ix=next(i for i,m in enumerate(request['messages']) if m.get('tool_call_id')==target['call_id'])
            request['messages'][ix]['content']=' '+target['content']
            following.write_bytes(runner.encode(request))
            with self.assertRaisesRegex(ValueError,'queued text'):
                controls.received_actions(case,path)
            del request['messages'][ix]
            following.write_bytes(runner.encode(request))
            with self.assertRaisesRegex(ValueError,'lacks the queued result'):
                controls.received_actions(case,path)

    def test_schedule_mutation_rejected(self):
        altered=deepcopy(self.cases)
        altered[0]['researcher_expected_answer']={}
        with self.assertRaisesRegex(ValueError,'exact independent'):
            controls.validate_schedule(altered,Path('/unused'))
