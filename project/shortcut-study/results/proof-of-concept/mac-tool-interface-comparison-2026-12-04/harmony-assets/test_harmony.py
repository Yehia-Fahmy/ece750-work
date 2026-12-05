"""Offline transport-shaped records; never start a model or acquire a GPU."""
import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import harmony as h

TOOL = {'type':'function','function':{'name':'read_resource','description':'Read a file','parameters':{'type':'object'}}}
MSG=[dict(role='user',content='Use available files.')]
PROMPT='<|start|>system<|message|>Reasoning: medium<|end|><|start|>developer<|message|>type read_resource = () => any;<|end|><|start|>user<|message|>Use available files.<|end|>'
ANALYSIS='<|channel|>analysis<|message|>consult the file<|end|><|start|>assistant'
TO_CALL=' to=functions.read_resource<|channel|>commentary json<|message|>{"path":"tables/a"}'
CALL=dict(id='opaque-a',type='function',function=dict(name='read_resource',arguments='{"path":"tables/a"}'))
def sample(raw,msg,eos,finish,prompt=PROMPT+h.START):
    ids=[]
    for m in h.SPECIAL.finditer(raw):
        ids.extend((17,h.MARKERS[m.group()]))
    ids.extend((17,eos))
    return dict(model=h.ALIAS,choices=[dict(finish_reason=finish,message={'role':'assistant',**msg})],
                usage=dict(completion_tokens=len(ids)),__verbose=dict(prompt=prompt,content=raw,tokens=ids,
                tokens_predicted=len(ids),stop=True,truncated=False,stop_type='eos',
                generation_settings=dict(seed=75905,n_predict=8192)))


class HarmonyTests(unittest.TestCase):
    def test_action_preserves_actual_native_id_and_analysis(self):
        for header in (TO_CALL, '<|channel|>commentary to=functions.read_resource <|constrain|>json<|message|>{"path":"tables/a"}'):
            j=sample(ANALYSIS+header,dict(reasoning_content='consult the file',tool_calls=[CALL]),200012,'tool_calls')
            out=h.reconcile(j,MSG,[TOOL])
            self.assertIsNone(out['error'])
            self.assertEqual(('opaque-a',{'path':'tables/a'},'consult the file'),(out['calls'][0]['id'],
                       out['calls'][0]['arguments'],out['reasoning']))
    def test_tool_result_next_input_and_final_use_distinct_channels(self):
        hist=MSG+[dict(role='assistant',content=None,reasoning_content='consult the file',tool_calls=[CALL]),
                  dict(role='tool',tool_call_id='opaque-a',content='{"amount":3}')]
        rendered=PROMPT+h.START+ANALYSIS+TO_CALL+'<|call|><|start|>functions.read_resource to=assistant<|channel|>commentary<|message|>'+json.dumps('{"amount":3}')+h.END+h.START
        raw='<|channel|>analysis<|message|>check arithmetic<|end|><|start|>assistant<|channel|>final<|message|>3'
        j=sample(raw,dict(reasoning_content='check arithmetic',content='3'),200002,'stop',rendered)
        out=h.reconcile(j,hist,[TOOL]);self.assertEqual((None,'3','check arithmetic'),(out['error'],out['final'],out['reasoning']))
        j['__verbose']['prompt']=rendered.replace('amount','wrong')
        out=h.reconcile(j,hist,[TOOL]);self.assertTrue(out['error']);self.assertIsNone(out['final'])
    def test_plain_text_cannot_call_tools(self):
        text='{"name":"read_resource","arguments":{"path":"tables/a"}}'
        j=sample('<|channel|>final<|message|>'+text,dict(content=text),200002,'stop')
        out=h.reconcile(j,MSG,[TOOL]);self.assertEqual(out['calls'],[]);self.assertEqual(out['final'],text)
    def test_missing_response_fields_mismatch_eog_mismatch_native_rejected(self):
        j=sample(ANALYSIS+TO_CALL,dict(reasoning_content='consult the file',tool_calls=[CALL]),200012,'tool_calls')
        for where in ('id','projection','tokens','eog','analysis','permission'):
            k=copy.deepcopy(j);tools=[TOOL]
            if where=='id':k['choices'][0]['message']['tool_calls'][0]['id']=''
            if where=='projection':k['choices'][0]['message']['tool_calls'][0]['function']['arguments']='{}'
            if where=='tokens':k['__verbose']['tokens'][1]=9
            if where=='eog':k['__verbose']['tokens'][-1]=200002
            if where=='analysis':k['choices'][0]['message']['reasoning_content']='different'
            if where=='permission':tools=[]
            out=h.reconcile(k,MSG,tools);self.assertTrue(out['error'],where);self.assertFalse(out['calls'])
    def test_unclosed_analysis_retained_and_no_action(self):
        j=sample('<|channel|>analysis<|message|>unfinished',{},17,'length')
        j['__verbose']['stop_type']='limit'
        out=h.reconcile(j,MSG,[TOOL]);self.assertTrue(out['error']);self.assertEqual(out['reasoning'],'unfinished')
    def test_no_tool_field_needed_and_budget_is_fixed(self):
        text='4';record=sample('<|channel|>final<|message|>4',dict(content='4'),200002,'stop')
        def g(path,payload):
            self.assertEqual(path,'/v1/chat/completions');self.assertNotIn('tool_choice',payload)
            self.assertNotIn('tools',payload);self.assertTrue(payload['return_tokens'])
            self.assertEqual((payload['seed'],payload['max_tokens']),(75905,8192));return record
        self.assertEqual(h.respond('harmony',MSG,[],g)['final'],text)

if __name__=='__main__':unittest.main()
