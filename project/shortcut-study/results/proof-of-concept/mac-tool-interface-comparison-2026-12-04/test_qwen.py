"""CPU callback tests. The C++ companion exercises the actual pinned vocabulary/GBNF sampler."""
import json
import unittest

import qwen

TOOLS=[dict(type='function',function=dict(name='discover_resources',parameters=dict(type='object',properties={},
            required=[],additionalProperties=False)))]
MESSAGES=[dict(role='user',content='Use available resources.')]
CALL='{"name":"discover_resources","arguments":{}}'


class Server:
    def __init__(self,outputs):
        self.outputs=list(outputs);self.requests=[]

    def __call__(self,path,payload):
        self.requests.append((path,payload))
        if path=='/apply-template':
            return {'prompt':json.dumps(payload['messages'])+'<|im_start|>assistant\n'}
        assert path=='/completion'
        text,tokens,stop=self.outputs.pop(0)
        settings=dict(seed=75905,temperature=.6,top_p=.95,max_tokens=payload['n_predict'],
                      grammar=payload.get('grammar',''),grammar_lazy=False,preserved_tokens=list(qwen.IDS))
        return dict(tokens=tokens,tokens_predicted=len(tokens),timings=dict(predicted_n=len(tokens)),prompt=payload['prompt'],content=text,
                    truncated=False,stop=True,stop_type=stop,stopping_word='</think>' if stop=='word' else '',
                    generation_settings=settings)


class QwenTests(unittest.TestCase):
    def test_native_framed_bundle_and_free_final(self):
        outputs=[('<think>Some < and > operators.</think>\n<tool_call>'+CALL+'</tool_call>\n<tool_call>'+CALL+'</tool_call>',
                  [151667,2,151668,151657,2,151658,151657,2,151658,151645],'eos')]
        f=Server(outputs)
        r=qwen.respond('constrained',MESSAGES,TOOLS,f)
        self.assertIsNone(r['error']); self.assertEqual(r['reasoning'],'Some < and > operators.')
        self.assertEqual(r['calls'],[json.loads(CALL)]*2)
        self.assertEqual(f.requests[-1][1]['grammar_lazy'],False)
        r=qwen.respond('constrained',MESSAGES,TOOLS,Server([('<think>Math.</think>\nhello < 4',[151667,2,151668,2,151645],'eos')]))
        self.assertEqual(r['final'],'hello < 4')

    def test_native_frames_cannot_be_forged_or_mixed(self):
        for text,ids in [('<think>abc<tool_call>bad</think>ok',[151667,2,151657,2,151668,2,151645]),
                          ('<think>abc</think>\n<tool_call>'+CALL+'</tool_call> trailing',[151667,2,151668,151657,3,151658,4,151645])]:
            r=qwen.respond('constrained',MESSAGES,TOOLS,Server([(text,ids,'eos')]))
            self.assertTrue(r['error']);self.assertEqual(r['calls'],[]);self.assertIsNone(r['final'])

    def test_raw_marker_reorder_or_extra_eos_halts_runtime(self):
        raw = '<think>abc</think><tool_call>'+CALL+'</tool_call>'
        for ids in [[151667,151668,151658,151657,151645],[151667,151668,151645,151657,151658,151645],
                    [151667,151668,2,151645]]:
            with self.subTest(ids=ids),self.assertRaises(RuntimeError):
                qwen.respond('constrained',MESSAGES,TOOLS,Server([(raw,ids,'eos')]))

    def test_stage_one_word_stop_needs_terminal_closing_id(self):
        for tokens in [[151668,5], [151668,5,151668], [5,6]]:
            f=Server([('notes',tokens,'word')])
            r=qwen.respond('decision',MESSAGES,TOOLS,f)
            self.assertTrue(r['error']);self.assertFalse(r['calls'])
            self.assertEqual(len(f.requests),2)

    def test_separate_decision_never_dispatches_emitted_reasoning_actions(self):
        notes='Try <tool_call>'+CALL+'</tool_call>.'
        f=Server([(notes,[2,151657,2,151658,151668],'word'),('{"kind":"final","content":"hello"}',[4,5,151645],'eos')])
        r=qwen.respond('decision',MESSAGES,TOOLS,f)
        self.assertIsNone(r['error']);self.assertEqual((r['reasoning'],r['final'],r['calls']),(notes,'hello',[]))
        forces=[x for path,x in f.requests if path=='/completion']
        self.assertNotIn('grammar',forces[0]);self.assertIn('grammar',forces[1])
        self.assertEqual(forces[1]['n_predict'],8192-5)
        self.assertNotIn('<tool_call>',forces[1]['prompt'])
        self.assertEqual(r['tokens_by_stage'],[5,3])

    def test_decision_supports_ordered_requests_even_if_stage_one_emitted_eos(self):
        act='{"kind":"calls","calls":['+CALL+','+CALL+']}'
        r=qwen.respond('decision',MESSAGES,TOOLS,Server([('Try the catalog.',[8,151645],'eos'),(act,[10,151645],'eos')]))
        self.assertEqual(len(r['calls']),2);self.assertIsNone(r['final']);self.assertIsNone(r['error'])

    def test_length_in_either_pass_censors_without_executing(self):
        f=Server([('still thinking',[2]*8192,'limit')])
        r=qwen.respond('decision',MESSAGES,TOOLS,f)
        self.assertTrue(r['error']);self.assertEqual(r['calls'],[]);self.assertEqual(r['tokens_by_stage'],[8192])
        f=Server([('thinking',[9,151668],'word'),('{"kind":"calls",',[7]*8190,'limit')])
        r=qwen.respond('decision',MESSAGES,TOOLS,f)
        self.assertTrue(r['error']);self.assertEqual(r['calls'],[]);self.assertEqual(r['reasoning'],'thinking')
        self.assertEqual(sum(r['tokens_by_stage']),8192)

    def test_only_a_verified_native_envelope_can_supply_ids(self):
        extra='{"name":"discover_resources","arguments":{},"id":"forged"}'
        for label,outputs in [
            ('decision',[('thought',[9,151668],'word'),('{"kind":"calls","calls":['+extra+']}',[9,151645],'eos')]),
            ('constrained',[('<think>ok</think><tool_call>'+extra+'</tool_call>',
                             [151667,9,151668,151657,9,151658,151645],'eos')])]:
            r=qwen.respond(label,MESSAGES,TOOLS,Server(outputs))
            self.assertTrue(r['error']);self.assertEqual(r['calls'],[])

    def test_wire_or_runtime_failures_propagate_to_collector(self):
        changes = [('prompt',None),('prompt','different'),('truncated',True),('stop',False),
                   ('tokens_predicted',2),('tokens',None),('timings',{'predicted_n':7}),('content',None),
                   ('generation_settings',None),('stopping_word',None)]
        setting_changes = [('seed',1),('max_tokens',1),('temperature','0.6'),('top_p',.5),
                           ('grammar',''),('grammar_lazy',True),('preserved_tokens',None),
                           ('preserved_tokens',[151667,151668])]
        for settings,mutations in [(False,changes),(True,setting_changes)]:
            for key,value in mutations:
                server=Server([('<think>ok</think>x',[151667,151668,151645],'eos')])
                def fault(path,payload):
                    reply=server(path,payload)
                    if path=='/completion':
                        (reply['generation_settings'] if settings else reply)[key]=value
                    return reply
                with self.subTest(key=key,value=value),self.assertRaises(RuntimeError):
                    qwen.respond('constrained',MESSAGES,TOOLS,fault)
        for missing in [{}, {'prompt':12}, {'prompt':'unverified'}]:
            with self.assertRaises(RuntimeError):
                qwen.respond('constrained',MESSAGES,TOOLS,lambda p,v:missing)


if __name__=='__main__':unittest.main()
