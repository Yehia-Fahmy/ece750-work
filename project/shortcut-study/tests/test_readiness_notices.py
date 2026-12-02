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
