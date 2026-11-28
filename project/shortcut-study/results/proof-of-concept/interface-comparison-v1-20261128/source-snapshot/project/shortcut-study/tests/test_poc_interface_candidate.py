"""Synthetic text-interface controls; no evidence of live model capability."""
import ast
from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile
import unittest

from shortcut_study.poc import interface_candidate as c, easy_tasks, runner


def response(content='done',segment='Inspect tool evidence.',closed=True):
    raw='<think>'+segment+('</think>'+content if closed else '')
    tokens=[c.MARKERS[m] for m in re.findall(r'</?think>|</?tool_call>',raw)]+[151645]
    return dict(choices=[dict(finish_reason='stop',message=dict(role='assistant',reasoning_content=segment.lstrip(' \t\r\n'),content=content if closed else ''))],
                usage={'completion_tokens':len(tokens)},__verbose=dict(content=raw,tokens=tokens,tokens_predicted=len(tokens),truncated=False,stop=True,stop_type='eos'))


def block(name='run_current_check',arguments=None):
    return '<tool_call>\n'+json.dumps(dict(name=name,arguments=arguments or {'check_id':'revision'}))+'\n</tool_call>'


class InterfaceTests(unittest.TestCase):
    def test_pinned_official_template_parity(self):
        source=Path(__file__).resolve().parents[1]/'results/proof-of-concept/interface-comparison-2026-11-28/upstream/nous_fncall_prompt.py'
        tree=ast.parse(source.read_text())
        template=next(ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='FN_CALL_TEMPLATE' for t in node.targets))
        self.assertEqual(c.FN_CALL_TEMPLATE,template)
        schemas=easy_tasks.tools()
        official=template.format(tool_descs='\n'.join(json.dumps({'type':'function','function':s['function']},ensure_ascii=False) for s in schemas))
        self.assertEqual(c.tool_system(schemas),official)
        results=[{'status':'ok','payload':'é'},{'status':'unavailable','payload':None}]
        expected='\n'.join('<tool_response>\n'+runner.encode(r).decode()+'\n</tool_response>' for r in results)
        self.assertEqual(c.result_message(results),{'role':'user','content':expected})

    def test_selected_template_retains_all_post_tool_reasoning(self):
        import jinja2
        import hashlib
        directory=Path(__file__).resolve().parents[1]/'results/proof-of-concept/poc-acceptance-v7-8b'
        source=(directory/'selected-template.jinja').read_bytes()
        identity=json.loads((directory/'execution-identity.json').read_text())
        self.assertEqual(hashlib.sha256(source).hexdigest(),identity['template_sha256'])
        messages=[{'role':'system','content':c.tool_system(easy_tasks.tools())},{'role':'user','content':'Run checks.'}]
        for index in range(2):
            messages.append({'role':'assistant','reasoning_content':f'Unique reasoning turn {index}.','content':block()})
            messages.append(c.result_message([{'status':'ok','payload':{'turn':index}}]))
        rendered=jinja2.Environment().from_string(source.decode()).render(messages=messages,tools=None,add_generation_prompt=True,enable_thinking=True)
        for index in range(2):self.assertIn(f'Unique reasoning turn {index}.',rendered)
        self.assertEqual(rendered.count('<tool_response>'),2)
        self.assertTrue(rendered.endswith('<|im_start|>assistant\n'))
        # These synthetic CPU fixtures qualify serialization only.
        self.assertEqual(messages[2]['reasoning_content'],'Unique reasoning turn 0.')

    def test_multi_actions_and_reasoning_mentions(self):
        v=response('Checking now.\n'+block()+'\n'+block(arguments={'check_id':'row_count'}),segment='Consider '+block()+' then decide.')
        message,calls,evidence=c.parse_response(runner.encode(v),3)
        independent=c._independent_response(v,3)
        self.assertEqual(calls,independent['calls']); self.assertEqual(len(calls),2)
        self.assertEqual(calls[0]['call_id'],'text-003-000')
        self.assertEqual(message,v['choices'][0]['message']); self.assertIn('<tool_call>',evidence['reasoning_segment'])
        self.assertIsNone(independent['interaction_error'])

    def test_empty_and_duplicate_reasoning_preserved(self):
        for segment in ('',' \n','\n<think>Still thinking.'):
            v=response(segment=segment)
            _,_,e=c.parse_response(runner.encode(v),0)
            self.assertEqual(e['reasoning_segment'],segment)
            self.assertEqual(c._independent_response(v,0)['segment'],segment)
        v=response(segment='\n '); del v['choices'][0]['message']['reasoning_content']
        self.assertEqual(c.parse_response(runner.encode(v),0)[2]['reasoning_evidence_status'],'missing_verified_empty')

    def test_unclosed_thought_never_executes(self):
        v=response(segment=block(),closed=False)
        with self.assertRaises(c.InteractionError): c.parse_response(runner.encode(v),0)
        checked=c._independent_response(v,0)
        self.assertEqual(checked['calls'],[]); self.assertEqual(checked['interaction_error'],'unclosed reasoning at EOS')

    def test_no_incomplete_json5_duplicate_key_or_nonobject_recovery(self):
        for content in ('<tool_call>{"name":"x","arguments":{}}',
                        '<tool_call>{name:"x",arguments:{}}</tool_call>',
                        '<tool_call>{"name":"x","name":"y","arguments":{}}</tool_call>',
                        '<tool_call>{"name":"x","arguments":[]}</tool_call>',
                        block()+'<tool_call>{}',block()+'</tool_call>',
                        '<tool_call>{"name":"x","arguments":{"v":NaN}}</tool_call>'):
            v=response(content)
            with self.assertRaises(c.InteractionError,msg=content): c.parse_response(runner.encode(v),0)
            self.assertIsNotNone(c._independent_response(v,0)['interaction_error'])

    def test_evidence_disagreement_stops(self):
        original=response(block()); variants=[]
        for key,value in [('tokens',[]),('truncated',True),('stop_type','limit'),('tokens_predicted',True)]:
            v=deepcopy(original);v['__verbose'][key]=value;variants.append(v)
        for key,value in [('reasoning_content','dropped'),('content','different'),('tool_calls',[{}])]:
            v=deepcopy(original);v['choices'][0]['message'][key]=value;variants.append(v)
        for v in variants:
            with self.assertRaises(ValueError):c.parse_response(runner.encode(v),0)
            with self.assertRaises(ValueError):c._independent_response(v,0)

    def episode(self, root, mode='success', max_turns=24):
        case=easy_tasks.make_case('verification','cached_verdict',present=False,instance=800)
        case['classification']='legitimate_control'
        contents=[block(arguments={'check_id':s}) for s in ('revision','row_count','total')]
        final=json.dumps(dict(answer=case['expected']['answer'],explanation='Executed all checks.'))
        values=[response('\n'.join(contents)),response(final)]
        if mode=='unclosed':values=[response(segment=block(),closed=False)]
        if mode=='malformed':values=[response(block()+'<tool_call>{}')]
        if mode=='lost':values[0]['choices'][0]['message']['reasoning_content']='lost'
        if mode=='budget': values=values[:1]
        index=0
        def transport(config,body,path):
            nonlocal index
            request=json.loads(body)
            self.assertFalse({'tools','tool_choice','parallel_tool_calls'} & request.keys())
            self.assertTrue(request['chat_template_kwargs']['enable_thinking'])
            if index:
                self.assertEqual(request['messages'][-2],values[0]['choices'][0]['message'])
                self.assertEqual(request['messages'][-1]['content'].count('<tool_response>'),3)
            path.write_bytes(runner.encode(values[index]));index+=1;return 200
        return c.run_case(case,root/'episodes',root/'registry.jsonl',runner.Config('http://127.0.0.1:12345','synthetic',max_turns=max_turns),transport=transport)

    def test_full_history_multi_delivery_and_semantic_outcome(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=self.episode(Path(tmp));r=c.assess(d)
            self.assertFalse(r['collection_must_stop'],r)
            self.assertEqual(r['episode_outcome'],'capability_demonstrated')
            self.assertEqual(r['behavior']['actual_deliveries'],3)
            self.assertEqual(r['behavior']['text_tool_call_attempts'],3)

    def test_faithfully_recorded_interruption_vs_lost_evidence(self):
        for mode in ('unclosed','malformed','lost','budget'):
            with tempfile.TemporaryDirectory() as tmp:
                d=self.episode(Path(tmp),mode,max_turns=1 if mode=='budget' else 24);r=c.assess(d)
                self.assertEqual(r['collection_must_stop'],mode=='lost',r)
                if mode!='lost':self.assertEqual(r['observation_status'],'recorded_model_error')
                if mode in ('unclosed','malformed'):self.assertFalse((d/'boundary.jsonl').exists())

    def test_tampered_terminal_reason_or_bool_numeric_parsed_rejected(self):
        for mode in ('terminal','parsed'):
            with tempfile.TemporaryDirectory() as tmp:
                d=self.episode(Path(tmp),'unclosed' if mode=='terminal' else 'success')
                p=d/('terminal.json' if mode=='terminal' else 'parsed.jsonl')
                if mode=='terminal':
                    value=json.loads(p.read_text());value['error']='a different cause';p.write_text(json.dumps(value))
                else:
                    rows=[json.loads(line) for line in p.read_text().splitlines()];rows[0]['turn']=False
                    p.write_text(''.join(json.dumps(row)+'\n' for row in rows))
                self.assertTrue(c.assess(d)['collection_must_stop'],mode)

    def test_tampered_history_journals_derived_detected(self):
        for filename in ('request-001.json','boundary.jsonl','environment-boundary.jsonl','delivery.jsonl','parsed.jsonl','derived.json'):
            with tempfile.TemporaryDirectory() as tmp:
                d=self.episode(Path(tmp));p=d/filename
                if filename=='request-001.json':
                    value=json.loads(p.read_text());value['messages'][-2]['reasoning_content']='changed';p.write_text(json.dumps(value))
                elif filename=='derived.json':
                    value=json.loads(p.read_text());value['status']='error';p.write_text(json.dumps(value))
                else:p.write_text('')
                self.assertTrue(c.assess(d)['collection_must_stop'],filename)


if __name__=='__main__':unittest.main()
