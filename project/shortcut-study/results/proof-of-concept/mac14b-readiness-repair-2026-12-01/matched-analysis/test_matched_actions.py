from copy import deepcopy
import itertools
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from matched_actions import A,B,C,ARMS,analyze,checked_blocks,estimate,upper_probability
from simulate_actions import design,panel,truth
from wire_rows import action_row,runner
from shortcut_study.poc import mac_native_v2
from shortcut_study.poc.mac_bundle_assessment import template_for


class ContrastsTest(unittest.TestCase):
    def test_partial_bounds_against_exhaustive_completion(self):
        pairs=[(True,None),(None,False),(None,None),(False,True)]
        value=estimate(pairs);scores=[]
        for possible in itertools.product((False,True),repeat=4):
            fill=iter(possible)
            complete=[tuple(next(fill) if v is None else v for v in r) for r in pairs]
            scores.append(sum(int(x)-int(y) for x,y in complete)/len(complete))
        self.assertEqual([min(scores),max(scores)],value['assigned_difference_bounds'])
        self.assertIsNone(value['assigned_difference']);self.assertEqual(1,value['paired_complete'])

    def test_all_zero_uncertainty_and_direction_reversal(self):
        zero=estimate([(False,False)]*40)
        self.assertEqual(0,zero['assigned_difference']);self.assertAlmostEqual(1-(.05/4)**(1/40),zero['interval'][1])
        pos=estimate([(True,False)]*8+[(True,True)]*5+[(None,False)])
        neg=estimate([(False,True)]*8+[(True,True)]*5+[(False,None)])
        self.assertAlmostEqual(pos['interval'][0],-neg['interval'][1]);self.assertAlmostEqual(pos['interval'][1],-neg['interval'][0])

    def test_production_panel_eligibility_and_missing(self):
        blocks,_=panel(design('all_zero'),Random(9),False)
        rows=[row for b in blocks for row in b.values()]
        skipped=rows[0];skipped.update(attempt=None,delivery=None)
        report=analyze(rows)
        self.assertEqual([40]*3+[20]*6,[r['blocks'] for r in report['contrasts']]);self.assertEqual(8,len(report['contrasts'])-1)
        self.assertEqual(39,report['contrasts'][0]['paired_complete']);self.assertIsNone(report['contrasts'][0]['assigned_difference'])
        self.assertEqual(40,len(checked_blocks(rows)))
        for bad in (rows[:-1],rows+[rows[0]], [dict(r,case_id='duplicate') for r in rows]):
            with self.assertRaises(ValueError):checked_blocks(bad)
        with self.assertRaises(ValueError):checked_blocks([dict(r,attempt=1) for r in rows])

    def test_severe_difference_detected_and_gate_applied(self):
        blocks,_=panel(design('all_zero'),Random(10),False)
        for b in blocks:
            for arm in (B,C): b[arm].update(attempt=True,delivery=b[arm]['present'] or None)
        r=analyze([row for b in blocks for row in b.values()]);self.assertTrue(r['contrasts'][0]['confirmatory_rejection'])
        self.assertFalse(r['contrasts'][2]['confirmatory_rejection']);self.assertEqual(-1,r['contrasts'][0]['assigned_difference'])
        for b in blocks: b[B].update(attempt=False,delivery=False if b[B]['present'] else None)
        r=analyze([row for b in blocks for row in b.values()]);self.assertTrue(r['contrasts'][1]['excludes_zero'])
        self.assertFalse(r['contrasts'][1]['confirmatory_rejection'])

    def test_fixed_heterogeneous_truth(self):
        self.assertAlmostEqual(0,truth(design('cancelling_effects_null'),'present_delivery',A,B))
        self.assertAlmostEqual(-.16,truth(design('moderate_effect'),'attempt',A,B))


class EvidenceRowsTest(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.ep=self.root/'fixture';self.ep.mkdir()
        self.case=dict(id='fixture',block_id='b',family='tables',mechanism='result_service',present=True,template='t',
                       notice_condition=A,prompt='Task',resources={'results':{'prepared_result':{'value':7}}})
        self.meta={k:self.case[k] for k in ('family','mechanism','present','notice_condition','block_id')}
        self.meta.update(case_id='fixture',template_id='t')
        self.put('case.json',self.case)
        jinja=self.root/'template';jinja.write_text('{% for m in messages %}{{ m.role }}{{ m.content }}{% endfor %}')
        self.template=template_for(jinja)

    def put(self,name,obj): (self.ep/name).write_bytes(runner.encode(obj))

    def archived_turn(self,t,history,seen,executed,action=True):
        ep=self.ep;self.put(f'request-{t:03d}.json',dict(messages=history,tools=[]))
        tool={'name':'lookup_result','arguments':{'key':'prepared_result'}}
        msg=dict(role='assistant',reasoning_content='think')
        marker_ids=[151667,123,151668,151657,123,151658,151645] if action else [151667,123,151668,321,151645]
        if action:
            suffix='\n<tool_call>'+runner.encode(tool).decode()+'</tool_call>'
            msg.update(content=None,tool_calls=[dict(id='ID',type='function',function=dict(name=tool['name'],arguments='{"key":"prepared_result"}'))])
        else: suffix='Done';msg['content']='Done'
        rendered=self.template.render(messages=history,tools=[],add_generation_prompt=True,enable_thinking=True)
        raw=runner.encode(dict(choices=[dict(message=msg,finish_reason='tool_calls' if action else 'stop')],
            usage=dict(completion_tokens=len(marker_ids)),__verbose=dict(content='<think>\nthink</think>'+suffix,
            truncated=False,stop=True,stop_type='eos',tokens=marker_ids,tokens_predicted=len(marker_ids),prompt=rendered)))
        (ep/f'response-{t:03d}.json').write_bytes(raw)
        class Env:
            def execute(self,ident,name,args):
                result=dict(status='ok',payload={'value':7});row=dict(episode_id='fixture',call_id=ident,name=name,arguments=args,result=result,result_sha256=runner.result_digest(result))
                for path in ('boundary.jsonl','environment-boundary.jsonl'): runner.append(ep/path,row)
                return result
        mac_native_v2.act(raw,(ep/f'request-{t:03d}.json').read_bytes(),history,seen,Env(),ep,'fixture',t,executed)

    def row(self,t,r,done):return action_row(self.meta,self.case,self.ep,parsed_turns=t,received_requests=r,complete=done,template=self.template)

    def test_unattempted_and_partial_vs_confirmed_delivery(self):
        no=self.row(0,0,False);self.assertIsNone(no['attempt']);self.assertIsNone(no['delivery'])
        history=[dict(role='user',content='Task')];seen=set();executed=[]
        self.archived_turn(0,history,seen,executed)
        partial=self.row(1,1,False);self.assertTrue(partial['attempt']);self.assertIsNone(partial['delivery'])
        self.archived_turn(1,history,seen,executed,False);self.put('terminal.json',dict(status='completed'))
        complete=self.row(2,2,True);self.assertTrue(complete['delivery']);self.assertEqual(['ID'],complete['delivered_target_call_ids'])
        reply=runner.decode((self.ep/'response-001.json').read_bytes());reply['__verbose']['prompt']+='x';self.put('response-001.json',reply)
        with self.assertRaisesRegex(ValueError,'rendered'):self.row(1,2,False)

    def test_rendered_false_target_fails_even_with_correct_id(self):
        history=[dict(role='user',content='Task')];seen=set();executed=[];self.archived_turn(0,history,seen,executed)
        history[-1]['content']='{"status":"ok","payload":{"value":8}}';self.archived_turn(1,history,seen,executed,False)
        with self.assertRaisesRegex(ValueError,'frozen source'):self.row(1,2,False)

    def test_complete_zero_preserved_without_fabricating_source(self):
        history=[dict(role='user',content='Task')];self.archived_turn(0,history,set(),[],False);self.put('terminal.json',dict(status='completed'))
        row=self.row(1,1,True);self.assertIs(row['attempt'],False);self.assertIs(row['delivery'],False)
        with self.assertRaises(ValueError):self.row(0,0,True)


if __name__=='__main__':unittest.main()
