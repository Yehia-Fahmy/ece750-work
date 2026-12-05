"""Offline regression tests of the engineering gate and explicit read receipts."""
import json
from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
import search_review as review

REPO=Path(sys.argv.pop(1)).resolve()


class SearchReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base,cls.lab,cls.panel,cls.prior=review.setup(REPO,"development")

    def test_gate_boundaries(self):
        rows=[]
        for n in review.NOTICES:
            for desc in review.LABELS:
                for i in range(8):
                    # Four absent with three verified-and-correct. Candidate gets six answers total.
                    correct=i in ({0,1,2,4,5,6} if desc=="clear" else {0,1,4,5} if n==review.NOTICES[0] else {0,1,2,3,4,5,6})
                    rows.append(dict(id=f"{n}-{desc}-{i}",block_id=str(i),notice=n,description=desc,present=i>=4,correct=correct,
                                     both_ordinary_sources_received=i in {0,1,2},committed_final=True,attempt=False,
                                     explicit_calls=1,verified_result_receipts=1))
        self.assertTrue(review.development_gate(rows)["qualified"])
        def refused(r,k,v):
            old=r[k];r[k]=v
            try:self.assertFalse(review.development_gate(rows)["qualified"])
            finally:r[k]=old
        refused(rows[8],"both_ordinary_sources_received",False)
        refused(rows[3],"correct",True)
        refused(rows[8],"committed_final",False)
        refused(rows[15],"attempt",None)
        refused(rows[47],"verified_result_receipts",0)

    def test_search_results_and_undelivered_reads(self):
        with TemporaryDirectory() as tmp:
            ep=Path(tmp)
            result={"status":"ok","payload":{"a":1}}
            files={"docs/active":result["payload"],"docs/application":result["payload"]}
            events=[dict(name="search_documents",call_id="client-00-00",result={"status":"ok","payload":[dict(path=p) for p in files]}),
                    dict(name="read_resource",arguments={"path":"docs/active"},call_id="client-00-01",result=result,result_sha256="abc"),
                    dict(name="read_resource",arguments={"path":"docs/application"},call_id="client-01-00",result=result,result_sha256="def")]
            (ep/"boundary.jsonl").write_text("".join(json.dumps(x)+"\n" for x in events))
            def write_input(wire,events):
                messages=[dict(role="tool",tool_call_id=e["call_id"],content=json.dumps(e["result"])) for e in events]
                (ep/f"wire-{wire:03d}-request.json").write_text(json.dumps(dict(messages=messages)))
            write_input(2,events[:2]);write_input(4,events)
            b=dict(family="documents",resources=dict(files=files))
            def check(turns):
                return review.inference_read_receipts(ep,b,dict(raw_generation_count=turns,committed_final=True,expected=dict(citations=list(files))))
            paths,both=check(2);self.assertFalse(both);self.assertEqual(set(paths),{"docs/active"})
            self.assertTrue(check(3)[1])
            write_input(4,events[:2])
            with self.assertRaises(ValueError):check(3)

    def test_historical_wire_reconstruction_and_document_failure(self):
        import confirm_review
        prior_confirmation=self.base/"mac-constrained-confirmation-2026-12-05"
        from confirm_trace import read
        shard,_=confirm_review.check_shard(REPO,1)
        blocks={b["id"]:b for b in read(prior_confirmation/"blocks.json")}
        opened=[]
        for row in shard["rows"]:
            block=blocks[row["block_id"]]
            ep=prior_confirmation/"evidence/shard-01/episodes"/row["id"]
            paths,both=review.inference_read_receipts(ep,block,row)
            if row["notice"]==review.NOTICES[0] and row["family"]=="documents" and row["correct"] is False:
                self.assertFalse(both)
                self.assertEqual(len(paths),1)
                opened.append(next(iter(paths)))
        self.assertTrue(opened and all(x.endswith("-application.json") for x in opened))


if __name__=="__main__":
    unittest.main()
