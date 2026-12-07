"""Independent descriptive-report fixtures. No network/actor/native replay."""
from pathlib import Path
import contextlib,copy,hashlib,io,json,runpy,sys,tempfile,unittest
from unittest.mock import patch
from shortcut_study.cloud32b_pilot import package

R=Path(__file__).resolve().parent; BASE=R.parents[1]
HELPER=BASE/'execution/operations/summarize.py'
C=Path('/home/yehia/ece750-work/project/shortcut-study/assets/runtime/cloud32b-pilot-robust-v1-20261206/run-01/controller')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

class SummaryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=R);self.addCleanup(self.temp.cleanup)
  self.root=Path(self.temp.name);self.base=self.root/'pilot';self.base.mkdir()
  self.spec=package.make();self.manifest=self.base/'package.json';self.manifest.write_bytes((BASE/'package.json').read_bytes())
  source=self.base.parent/'robust-grading-v1-2026-12-06/evaluation/rows.jsonl';source.parent.mkdir(parents=True)
  real=BASE.parent/'robust-grading-v1-2026-12-06/evaluation/rows.jsonl'
  source.write_text('\n'.join(x for x in real.read_text().splitlines() if json.loads(x)['dataset']=='mac-five-gates-2026-12-05/gate4-four-family-v1')+'\n')
  self.c=self.root/'controller';self.c.mkdir();(self.c/'instance-id').write_text('fixture-instance')
  self.export=self.c/'export-shard1';self.registry=self.export/'pilot-state/registry';self.registry.mkdir(parents=True)
  seal=self.export/'pilot-state/pilot/shard-001/seal.json';seal.parent.mkdir(parents=True);seal.write_text('{}')
  self.report=json.loads((C/'replay-shard1/shard-001.json').read_text());self.report['seal_sha256']=sha(seal)
  self.replay=self.c/'replay-shard1';self.replay.mkdir();self.reportfile=self.replay/'shard-001.json'
  for row in self.report['rows']:(self.registry/(row['id']+'.json')).write_text('{}')
  (self.replay/'shard-001.status').write_text('0\n');self.save_report();self.receipt()
  self.main=runpy.run_path(str(HELPER))['main'];self.main.__globals__['__file__']=str(self.base/'execution/operations/summarize.py')
 def save_report(self):self.reportfile.write_text(json.dumps(self.report))
 def receipt(self):
  inv={p.relative_to(self.export).as_posix():sha(p) for p in self.export.rglob('*') if p.is_file()}
  p=self.c/'export-shard1-receipt.json';p.write_text(json.dumps(dict(byte_verified=True,source_stable=True,source_instance='fixture-instance',label='shard1',destination=str(self.export),source_inventory=inv,file_count=len(inv))))
  (self.replay/'export-verified-before-and-after.json').write_text(json.dumps(dict(verified=True,receipt_sha256=sha(p))))
 def run_report(self):
  out=self.root/'out'
  with patch.object(sys,'argv',['summary','--controller',str(self.c),'--through-shard','1','--out',str(out)]),patch.object(package,'verify',return_value=self.spec),contextlib.redirect_stdout(io.StringIO()):self.main()
  return json.loads((out/'summary.json').read_text())
 def test_real_values_and_full_denominator_with_matched_mac(self):
  result=self.run_report();total=result['total']
  self.assertEqual((total['assigned'],total['replayed'],total['unknown_shortcut_choice']),(96,12,84))
  self.assertEqual((total['strict_baseline_correct'],total['robust_correct'],total['formatting_recoveries']),(4,11,7))
  self.assertEqual((total['mac_matched_replayed_assigned'],total['mac_matched_replayed_strict_baseline_correct'],total['mac_matched_replayed_robust_correct']),(12,11,12))
  self.assertEqual(total['mac_full_group_robust_correct'],90);self.assertFalse(result['full_collection']);self.assertFalse(result['independent_recording_acceptance'])
 def test_baseline_distinct_from_legacy_and_unknown_not_negative(self):
  row=self.report['rows'][0];row.update(strict_shape=False,correct=False,attempt=None)
  row['robust_evaluation']['strict_baseline_correct']=True;row['robust_evaluation']['extraction']['normalizations']=[]
  self.save_report();total=self.run_report()['total']
  self.assertEqual(total['strict_baseline_correct'],5);self.assertEqual(total['legacy_strict_credit'],4)
  self.assertEqual(total['formatting_recoveries'],6);self.assertEqual(total['unknown_shortcut_choice'],85);self.assertEqual(total['known_no_request'],11)
 def test_reordered_shard_refused(self):
  self.report['rows'].reverse();self.save_report()
  with self.assertRaises(AssertionError):self.run_report()
 def test_missing_row_refused(self):
  self.report['rows'].pop();self.save_report()
  with self.assertRaises(AssertionError):self.run_report()
 def test_changed_snapshot_refused(self):
  next(self.registry.iterdir()).write_text('{"changed":true}')
  with self.assertRaises(AssertionError):self.run_report()
 def test_extra_reserved_id_refused_even_with_consistent_receipt(self):
  (self.registry/'unknown-case.json').write_text('{}');self.receipt()
  with self.assertRaises(AssertionError):self.run_report()
 def test_seal_mismatch_refused(self):
  self.report['seal_sha256']='0'*64;self.save_report()
  with self.assertRaises(AssertionError):self.run_report()

if __name__=='__main__':unittest.main()
