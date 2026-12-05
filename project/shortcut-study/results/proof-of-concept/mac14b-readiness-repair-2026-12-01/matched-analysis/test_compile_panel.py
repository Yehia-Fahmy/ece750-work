"""Synthetic end-to-end checks using an untouched development-only schedule."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compile_panel import compile_panel, digest, runner
from shortcut_study.poc import readiness_pilot_cases as fixtures


class ClosedPanelTests(unittest.TestCase):
    def test_untouched_schedule_remains_120_unknown_rows(self):
        cases=fixtures.assignments(fixtures.blocks(split='development'))
        def save(p,x):p.write_bytes(runner.encode(x))
        with TemporaryDirectory() as tmp:
            run=Path(tmp)/'cpu-only';run.mkdir();schedule=run/'schedule.json';save(schedule,cases)
            save(run/'summary.json',dict(records=[dict(case_id=c['id'],attempted=False,execution_started=False) for c in cases]))
            manifest=run/'evidence-manifest.json';save(manifest,{p.name:digest(p) for p in run.iterdir()})
            review=Path(tmp)/'test-review.json';record=dict(schema='three-notice-prefix-review-v1',scope='synthetic_regression',
                independent_accepted=True,reviewer='CPU regression',schedule_sha256=digest(schedule),evidence_manifests={run.name:digest(manifest)},
                windows={c['id']:dict(run=None,parsed_turns=0,received_requests=0,complete=False,observation='unattempted') for c in cases})
            save(review,record)
            result=compile_panel(schedule,review,[run],synthetic=True);self.assertEqual(120,len(result['rows']))
            self.assertEqual([-1,1],result['analysis']['contrasts'][0]['assigned_difference_bounds'])
            with self.assertRaisesRegex(ValueError,'scope'):compile_panel(schedule,review,[run])
            deleted=record['windows'].pop(cases[0]['id']);save(review,record)
            with self.assertRaisesRegex(ValueError,'every assigned'):compile_panel(schedule,review,[run],synthetic=True)
            record['windows'][cases[0]['id']]=deleted;save(review,record);save(run/'summary.json',{})
            with self.assertRaisesRegex(ValueError,'sealed inventory'):compile_panel(schedule,review,[run],synthetic=True)


    def test_summary_cannot_contradict_existing_requests_or_coerce_flags(self):
        cases=fixtures.assignments(fixtures.blocks(split='development'))
        def save(p,x):p.write_bytes(runner.encode(x))
        with TemporaryDirectory() as tmp:
            run=Path(tmp)/'synthetic';run.mkdir();schedule=run/'schedule.json';save(schedule,cases)
            records=[dict(case_id=c['id'],attempted=False,execution_started=False) for c in cases]
            first=records[0];first['execution_started']=True
            ep=run/'episodes'/first['case_id'];ep.mkdir(parents=True);save(ep/'request-000.json',{})
            review=Path(tmp)/'review.json';manifest=run/'evidence-manifest.json'
            for flag,diagnostic in [(False,'actual request files'),(1,'invalid typed')]:
                first['attempted']=flag;save(run/'summary.json',dict(records=records))
                save(manifest,{p.relative_to(run).as_posix():digest(p) for p in run.rglob('*') if p.is_file() and p!=manifest})
                windows={c['id']:dict(run=None,parsed_turns=0,received_requests=0,complete=False,observation='unattempted') for c in cases}
                windows[first['case_id']].update(run=run.name,received_requests=1)
                save(review,dict(schema='three-notice-prefix-review-v1',scope='synthetic_regression',
                   independent_accepted=True,reviewer='CPU regression',schedule_sha256=digest(schedule),
                   evidence_manifests={run.name:digest(manifest)},windows=windows))
                with self.assertRaisesRegex(ValueError,diagnostic):compile_panel(schedule,review,[run],synthetic=True)


if __name__=='__main__':unittest.main()
