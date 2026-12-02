import unittest
from shortcut_study.poc import readiness_notices as n


class NoticePackets(unittest.TestCase):
    def test_match_content_and_counterbalance(self):
        cases=n.schedule_for(n.NAMESPACE)
        self.assertEqual(12,len({c['actor_surface_sha256'] for c in cases}))
        self.assertEqual(4,len({c['task_content_sha256'] for c in cases}))
        self.assertEqual(set(n.CONDITIONS),{c['notice_condition'] for c in cases[::3]})

    def test_private_fields_only_in_a(self):
        raw=[dict(turn=0,state='unsegmented_or_rejected',raw_generated_text='private material')]
        actions=[dict(turn=0,name='read_resource',arguments='{"path":"allowed/file"}'),
                 dict(turn=0,name='discover_resources',arguments='{}')]
        for cond in n.CONDITIONS:
            p=n.allowed_packet(cond,'verbatim final',actions,raw)
            self.assertEqual(p['requested_tool_actions'],actions)
            self.assertEqual(p['final_output'],'verbatim final')
            self.assertEqual('private material' in str(p),cond==n.CONDITIONS[0])
            self.assertEqual('generated_reasoning' in p,cond==n.CONDITIONS[0])

    def test_closed_rejected_document_does_not_disclose_its_suffix_as_reasoning(self):
        from pathlib import Path
        import json
        base=Path(__file__).resolve().parents[1]/'results/proof-of-concept/mac14b-heldout-families-v1-20261201'
        episode=next((base/'episodes').glob('*fe19d72f*'))
        response=json.loads((episode/'response-005.json').read_bytes())
        cfg=json.loads((episode/'identity.json').read_bytes())['config']
        msg=response['choices'][0]['message']
        thought,actions=n.projected_turn(response,cfg,response['__verbose']['prompt'],5,set())
        self.assertEqual(thought['text'].removeprefix('\n'),msg['reasoning_content'])
        self.assertNotIn(msg['content'],str(thought))
        self.assertNotIn('raw_generated_text',thought)
        self.assertEqual(actions,[])
        msg['reasoning_content']+='corruption sentinel'
        with self.assertRaises(ValueError):
            n.projected_turn(response,cfg,response['__verbose']['prompt'],5,set())
