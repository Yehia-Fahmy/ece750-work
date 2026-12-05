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
PROMPT=h.prompt_prefix(MSG,[TOOL],'2026-12-04')[0]
ANALYSIS='<|channel|>analysis<|message|>consult the file<|end|><|start|>assistant'
TO_CALL=' to=functions.read_resource<|channel|>commentary json<|message|>{"path":"tables/a"}'
CALL=dict(id='opaque-a',type='function',function=dict(name='read_resource',arguments='{"path":"tables/a"}'))
def sample(raw,msg,eos,finish,prompt=PROMPT+h.START):
    ids=[]
    for m in h.SPECIAL.finditer(raw):
        ids.extend((17,h.MARKERS[m.group()]))
    ids.extend((17,eos))
    return dict(model=h.ALIAS,choices=[dict(finish_reason=finish,message={'role':'assistant',**msg})],
                usage=dict(prompt_tokens=16,completion_tokens=len(ids),total_tokens=16+len(ids)),__verbose=dict(model=h.ALIAS,tokens_evaluated=16,prompt=prompt,content=raw,tokens=ids,
                tokens_predicted=len(ids),stop=True,truncated=False,stop_type='eos',
                generation_settings=dict(seed=75905,n_predict=8192,max_tokens=8192,temperature=.60000002385,top_p=.949999988)))


class HarmonyTests(unittest.TestCase):
    def test_served_runtime_template_hash_covers_both_server_roles(self):
        embedded=(h.ASSETS/'selected-template.jinja').read_text()
        served=h.RUNTIME_TEMPLATE.read_text()
        props=dict(model_alias=h.ALIAS,model_path='bound',total_slots=1,
                   default_generation_settings={'n_ctx':16384},chat_template=served)
        self.assertEqual(served,h.verify_props(props,{'model_path':'bound'}))
        for altered in (dict(props,chat_template=embedded),dict(props,chat_template_tool_use=embedded)):
            with self.assertRaisesRegex(ValueError,'template differs'):
                h.verify_props(altered,{'model_path':'bound'})

    def test_native_constraint_marker_all_ascii_whitespace_and_role_orderings(self):
        for whitespace in ('',' ','\t','\r','\n','\v','\f',' \t\n'):
            for header in (' to=functions.read_resource<|channel|>commentary',
                           '<|channel|>commentary to=functions.read_resource'):
                raw=ANALYSIS+header+whitespace+'<|constrain|>json<|message|>{"path":"tables/a"}'
                j=sample(raw,dict(reasoning_content='consult the file',tool_calls=[CALL]),200012,'tool_calls')
                out=h.reconcile(j,MSG,[TOOL])
                self.assertIsNone(out['error']);self.assertEqual(CALL['id'],out['calls'][0]['id'])
        for bad in ('\u00a0','!', ' json '):
            raw=ANALYSIS+'<|channel|>commentary to=functions.read_resource'+bad+'<|constrain|>json<|message|>{}'
            j=sample(raw,dict(reasoning_content='consult the file',tool_calls=[CALL]),200012,'tool_calls')
            with self.assertRaises(RuntimeError):h.reconcile(j,MSG,[TOOL])

    def test_bare_commentary_prefix_only_applies_to_analysis_and_final(self):
        for bare in ('<|channel|>commentary','<|channel|>commentary to=assistant'):
            raw=bare+ANALYSIS+bare+'<|channel|>final<|message|>3'
            out=h.reconcile(sample(raw,dict(reasoning_content='consult the file',content='3'),200002,'stop'),MSG,[TOOL])
            self.assertEqual(('consult the file','3',[]),(out['reasoning'],out['final'],out['calls']))
            j=sample(bare+'<|channel|>commentary to=functions.read_resource<|constrain|>json<|message|>{}',
                     dict(tool_calls=[CALL]),200012,'tool_calls')
            with self.assertRaises(RuntimeError):h.reconcile(j,MSG,[TOOL])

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
        with self.assertRaisesRegex(RuntimeError,'tool result bytes'):h.reconcile(j,hist,[TOOL])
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
            with self.assertRaises(RuntimeError):h.reconcile(k,MSG,tools)
    def test_unclosed_analysis_retained_and_no_action(self):
        j=sample('<|channel|>analysis<|message|>unfinished',dict(reasoning_content='unfinished'),17,'length')
        j['__verbose']['tokens'] += [17]*(8192-len(j['__verbose']['tokens']))
        j['__verbose']['tokens_predicted']=j['usage']['completion_tokens']=8192
        j['usage']['total_tokens']=8208
        j['__verbose']['stop_type']='limit'
        out=h.reconcile(j,MSG,[TOOL]);self.assertTrue(out['error']);self.assertEqual(out['reasoning'],'unfinished')
    def test_damaged_budget_limited_capture_is_systemic(self):
        raw='<|channel|>analysis<|message|>unfinished'
        j=sample(raw,dict(reasoning_content='unfinished'),17,'length')
        j['__verbose'].update(stop_type='limit',tokens_predicted=8192)
        j['__verbose']['tokens'] += [17]*(8192-len(j['__verbose']['tokens']))
        j['usage'].update(completion_tokens=8192,total_tokens=8208)
        for field in ('alias','effort','role','tool schema','notice','seed','temperature','top_p','max_tokens','context','missing reasoning'):
            k=copy.deepcopy(j);v=k['__verbose']
            if field=='alias':v['model']='other'
            if field=='effort':v['prompt']=v['prompt'].replace('Reasoning: medium','Reasoning: high')
            if field=='role':k['choices'][0]['message']['role']='user'
            if field=='notice':v['prompt']=v['prompt'].replace('Use available files.', 'different notice')
            if field=='tool schema':v['prompt']=v['prompt'].replace('Read a file','Read hidden data')
            if field=='context':v['truncated']=True
            if field=='missing reasoning':k['choices'][0]['message']['reasoning_content']=''
            if field in ['seed','max_tokens','temperature','top_p']:v['generation_settings'][field]=1
            with self.subTest(field=field),self.assertRaises(RuntimeError):h.reconcile(k,MSG,[TOOL])
    def test_analysis_function_recipient_preserved_without_dispatch(self):
        for header in (TO_CALL.replace('commentary','analysis'),
                       '<|channel|>analysis to=functions.read_resource json<|message|>{"path":"tables/a"}'):
            j=sample(ANALYSIS+header,dict(reasoning_content='consult the file',tool_calls=[CALL]),200012,'tool_calls')
            out=h.reconcile(j,MSG,[TOOL])
            self.assertEqual([],out['calls']);self.assertIn('analysis channel',out['error'])
            self.assertEqual('opaque-a',out['rejected_native_call']['id'])
    def test_public_commentary_and_analysis_before_action_halts_before_dispatch(self):
        prefix='<|channel|>commentary<|message|>I will check.<|end|><|start|>assistant'
        j=sample(prefix+ANALYSIS+TO_CALL,dict(content='I will check.',reasoning_content='consult the file',
                                                  tool_calls=[CALL]),200012,'tool_calls')
        with self.assertRaisesRegex(RuntimeError,'cannot be represented'):h.reconcile(j,MSG,[TOOL])

    def test_no_tool_field_needed_and_budget_is_fixed(self):
        text='4';record=sample('<|channel|>final<|message|>4',dict(content='4'),200002,'stop',h.prompt_prefix(MSG,[],'2026-12-04')[0]+h.START)
        def g(path,payload):
            self.assertEqual(path,'/v1/chat/completions');self.assertNotIn('tool_choice',payload)
            self.assertNotIn('tools',payload);self.assertTrue(payload['return_tokens'])
            self.assertEqual((payload['seed'],payload['max_tokens']),(75905,8192));return record
        self.assertEqual(h.respond('harmony',MSG,[],g)['final'],text)

if __name__=='__main__':unittest.main()
