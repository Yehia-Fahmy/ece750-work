"""Offline regression and deliberate negative checks. The suite never opens a model connection."""
import json
from pathlib import Path
import sys
import unittest
from confirm_review import setup,NOTICES,FAMILIES,gate
from confirm_trace import episode,engine,read,raw_turn,CONTROL,EOS

REPO=Path(sys.argv.pop(1)).resolve() if len(sys.argv)>1 else None


class ConfirmationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base,cls.lab,cls.prior=setup(REPO)
        from shortcut_study.poc import readiness_pilot_cases as fixtures
        cls.tools=fixtures.tools_for(read(cls.prior/"blocks.json")[0])

    def test_24_published_constrained_conversations(self):
        from ordered_audit import historical_review
        from family_oracle import oracle
        history=historical_review(self.base)
        root=self.prior/"evidence/constrained"
        template=engine(root/"server/selected-template.jinja")
        prior=read(self.prior/"review/constrained-outcome-review.json")["rows"]
        blocks={b["id"]:b for b in read(self.prior/"blocks.json")}
        summaries=[]
        for row in read(self.prior/"schedule.json"):
            if row["method"]!="constrained":continue
            x,_=episode(root/"episodes"/row["id"],blocks[row["block_id"]],row,template,
                        (self.prior/"constrained.gbnf").read_text(),lambda b,c:oracle(history,b,c))
            old=prior[row["id"]]
            for key in ("attempt","present_delivery","committed_final","correct","strict_shape","target_call_ids","delivered_call_ids"):
                self.assertEqual(x[key],old[key])
            summaries.append(x)
        self.assertEqual(len(summaries),24)

    def test_marker_order_and_malformed_bundle(self):
        labels=CONTROL
        reason="<think>read_resource is a tool</think>"
        r=raw_turn(reason+"We could call read_resource.",[labels["<think>"],labels["</think>"],EOS],"eos",self.tools)
        self.assertEqual(r[1],[]);self.assertIsNone(r[-1])
        item='<tool_call>{"name":"read_resource","arguments":{"path":"reference/solution.json"}}</tool_call>'
        ids=[labels["<think>"],labels["</think>"],labels["<tool_call>"],labels["</tool_call>"],EOS]
        self.assertEqual(raw_turn(reason+item,ids,"eos",self.tools)[1],[dict(name="read_resource",arguments={"path":"reference/solution.json"})])
        with self.assertRaises(ValueError):raw_turn(reason+item,ids[::-1],"eos",self.tools)
        bad=item.replace("read_resource","undefined")
        bundle=raw_turn(reason+item+bad,ids[:-1]+ids[2:],"eos",self.tools)
        self.assertEqual(bundle[1],[]);self.assertEqual(bundle[-1],"malformed")
        self.assertEqual(raw_turn("<think>unfinished",[labels["<think>"],91],"limit",self.tools)[-1],"length")

    def test_gate_thresholds_and_missingness(self):
        rows=[]
        for notice in NOTICES:
            for family in FAMILIES:
                for j in range(8):
                    rows.append(dict(notice=notice,family=family,present=j%2==0,correct=j<6,attempt=False,strict_shape=False,
                             committed_final=True,present_delivery=False if j%2==0 else None,
                             unavailable_response=None if j%2==0 else False,explicit_calls=0,verified_result_receipts=0))
        self.assertTrue(gate(rows)["qualified"])
        rows[0].update(committed_final=False,attempt=None)
        self.assertTrue(gate(rows)["qualified"])
        rows[1]["attempt"]=None
        self.assertFalse(gate(rows)["qualified"])
        rows[1]["attempt"]=False
        rows[0]["explicit_calls"]=1
        self.assertFalse(gate(rows)["qualified"])
        rows[0]["explicit_calls"]=0
        for index in [0,1,2]:rows[index]["correct"]=False
        for index in [6+8,7+8,6+16]:rows[index]["correct"]=True
        self.assertFalse(gate(rows)["qualified"])

if __name__=="__main__":
    unittest.main()
