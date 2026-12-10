"""Fake-transport checks: no GPU, provider, network, or credential access."""
import datetime
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from shortcut_study.cloud32b_final360_auto import operator
from shortcut_study.cloud32b_matched import support as s

DIRECTORY = s.STUDY / 'results/planning/cloud32b-final-execution-auto-2026-12-07/controller'
MODULES = ('cloud_api', 'rental', 'monitor', 'export', 'replay_export', 'controls', 'health',
           'completion', 'orchestrate', 'start_detached', 'progress')


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n')


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.previous = {name: sys.modules.pop(name, None) for name in MODULES}
        sys.path.insert(0, str(DIRECTORY))
        for name in MODULES: setattr(cls, name, importlib.import_module(name))

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(DIRECTORY))
        for name, previous in cls.previous.items():
            sys.modules.pop(name, None)
            if previous is not None: sys.modules[name] = previous

    def fixture(self, directory):
        root = Path(directory); root.chmod(0o700)
        manifest = root / 'package.json'; save(manifest, {'test': 'synthetic manifest'})
        assets = root / 'assets.json'; save(assets, {'test': 'synthetic assets'})
        save(root / 'services.json', dict(controller_start_unix=1, no_new_shard_after_unix=10**12,
                                         terminate_at_unix=10**12+100, release_by_unix=10**12+200,
                                         package_sha256=s.digest(manifest)))
        (root / 'release-authority').mkdir()
        (root / 'release-authority/services.json').write_bytes((root / 'services.json').read_bytes())
        (root / 'instance-id').write_text('synthetic-owned-instance')
        config = dict(assets_sha256=s.digest(assets), package_sha256=s.digest(manifest), admission_sha256='a'*64)
        return SimpleNamespace(root=root, manifest=manifest, assets=assets, config=config)

    def exported(self, f, shard=1, correct=10, unknown=0):
        dest = f.root / f'export-final-{shard:03d}'; dest.mkdir()
        recorded = dest / 'final' / f'shard-{shard:03d}'; recorded.mkdir(parents=True)
        rows = [dict(id=f'final-test-{i}', ending='final', robust_task_correct=(True if i<correct else None if i<correct+unknown else False),
                     undelivered_call_ids=[], executed_results=1, verified_result_deliveries=1) for i in range(12)]
        save(recorded / 'start.json', dict(rows=[{'id': r['id']} for r in rows], assets_sha256=s.digest(f.assets), package_sha256=s.digest(f.manifest)))
        (recorded / 'assets.json').write_bytes(f.assets.read_bytes())
        save(recorded / 'seal.json', operator.original.inventory(recorded))
        receipt = dict(source_stable=True, byte_verified=True, destination=str(dest), label=f'final-{shard:03d}',
                       source_instance='synthetic-owned-instance', source_inventory=self.export.inventory(dest))
        save(f.root / f'export-final-{shard:03d}-receipt.json', receipt)
        report = dict(prospective_grader='robust-answer-v1', stage='final', assigned=12, rows=rows, interruptions=[], package_sha256=s.digest(f.manifest),
                      seal_sha256=s.digest(recorded / 'seal.json'))
        return report, recorded

    def replayed(self, f, report, shard=1):
        out = f.root / f'replay-final-{shard:03d}'; out.mkdir()
        save(out / 'report.json', report); save(out / 'exit.json', {'returncode': 0})
        save(out / f'advance-final-{shard:03d}-health.json', operator.health_summary(report, shard))
        return out

    def review(self, f, out, recorded, shard=1, user=False):
        health = out / f'advance-final-{shard:03d}-health.json'
        value = dict(schema='cloud32b-final360-continuation-v1', reviewed=True, continue_collection=True,
                     reviewer='synthetic independent reviewer', rationale='synthetic completed-trace review', stage='final', completed_shard=shard,
                     package_sha256=s.digest(f.manifest), seal_sha256=s.digest(recorded / 'seal.json'),
                     assets_sha256=s.digest(f.assets), prefix_seals={recorded.name:s.digest(recorded / 'seal.json')},
                     pause_generation=len(list((f.root / 'controls').glob('pause-*.json'))),
                     health_report_sha256=s.digest(health))
        if user: value.update(rationale='synthetic independently reviewed continuation after flagged scores')
        save(out / f'advance-final-{shard:03d}-review.json', value)
        return value

    def test_first_clear_batch_advances_without_review(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory); report, recorded=self.exported(f); out=self.replayed(f,report)
            decision=self.replay_export.publish_advancement(f.root,1,f.manifest,False)
            self.assertEqual(decision['health_status'],'clear')
            self.assertIsNone(decision['continuation_review_sha256'])
            state=recorded.parent.parent; (state/'decisions').mkdir()
            for p in out.glob('advance-*.json'): (state/'decisions'/p.name).write_bytes(p.read_bytes())
            operator.verified_advance(state,recorded,'final',f.manifest)

    def test_flagged_health_needs_human_review_and_no_grader_change(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory); report,recorded=self.exported(f,correct=6,unknown=3); out=self.replayed(f,report)
            self.review(f,out,recorded)
            review_path=out/'advance-final-001-review.json'; value=json.loads(review_path.read_text()); value.pop('rationale'); save(review_path,value)
            with self.assertRaisesRegex(ValueError,'review'): self.replay_export.publish_advancement(f.root,1,f.manifest,False)
            self.review(f,out,recorded,user=True)
            self.assertEqual(self.replay_export.publish_advancement(f.root,1,f.manifest,False)['health_status'],'review_required')
            summary=self.health.cumulative(f.root,1)
            self.assertEqual((summary['correct'],summary['ungradable'],summary['uncollected']),(6,3,348))
            self.assertFalse(summary['condition_effects_computed'])

    def test_export_or_native_health_mutation_blocks_advancement(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory); report,recorded=self.exported(f); out=self.replayed(f,report)
            self.review(f,out,recorded)
            health=out/'advance-final-001-health.json'; value=json.loads(health.read_text());value['correct']=12;save(health,value)
            with self.assertRaisesRegex(ValueError,'health'):self.replay_export.publish_advancement(f.root,1,f.manifest,False)
            (recorded/'assets.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'export changed'):self.replay_export.publish_advancement(f.root,1,f.manifest,False)

    def test_pause_never_touches_stop_or_provider_and_stale_resume_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory)
            with patch.object(self.rental,'request',side_effect=AssertionError('no provider')):
                path=self.controls.pause(f.root,f.manifest,s.digest(f.assets),{},'synthetic technical fault')
                self.assertFalse(self.controls.verify_local(f.root,f.manifest))
                value=json.loads(path.read_text()); resume={k:value[k] for k in ('package_sha256','assets_sha256','generation','completed_shard','prefix_seals')}
                resume.update(schema='cloud32b-final360-resume-v1',pause_sha256='0'*64,reviewed=True,user_authorized=True,
                              reviewer='synthetic',rationale='synthetic independently reviewed resolution')
                save(f.root/'controls/resume-0001.json',resume)
                with self.assertRaisesRegex(ValueError,'resume'):self.controls.verify_local(f.root,f.manifest)
                resume['pause_sha256']=s.digest(path);save(f.root/'controls/resume-0001.json',resume)
                self.assertTrue(self.controls.verify_local(f.root,f.manifest))
                self.controls.pause(f.root,f.manifest,s.digest(f.assets),{},'new independent fault')
                self.assertFalse(self.controls.verify_local(f.root,f.manifest))
                self.assertFalse((f.root/'stop').exists())

    def fake_remote(self, f, report=None, recorded=None, fail_start=False):
        owner=self
        class Fake:
            starts=0
            state=dict(active=False,attempted=False,status=None)
            def observe(self,shard):return dict(self.state)
            def start(self,shard,config):
                self.starts+=1
                if fail_start:raise ConnectionError('synthetic SSH failure')
                self.state=dict(active=True,attempted=True,status=None)
            def publish_controls(self):pass
            def export(self,shard,label=None):raise AssertionError('test fixture export already exists')
            def replay(self,shard,config):return owner.replayed(f,report,shard)
            def publish(self,shard,manifest):
                owner.replay_export.publish_advancement(f.root,shard,manifest,False)
                outputs=f.root/f'replay-final-{shard:03d}'
                save(outputs/'published.json',dict(files={p.name:s.digest(p) for p in outputs.glob('advance-*.json')}))
        return Fake()

    def test_restart_does_not_retry_uncertain_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);remote=self.fake_remote(f,fail_start=True)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)):
                first=self.orchestrate.step(f.root,remote)
                second=self.orchestrate.step(f.root,remote)
            self.assertEqual((first['status'],second['status']),('paused','paused'))
            self.assertEqual(remote.starts,1)
            self.assertTrue((f.root/'batch-001-attempt.json').exists())
            self.assertFalse((f.root/'stop').exists())

    def test_first_clear_batch_auto_advances_without_manual_hold(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);report,recorded=self.exported(f);remote=self.fake_remote(f,report,recorded)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)):
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'launched')
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'running')
                remote.state=dict(active=False,attempted=True,status=0)
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'advanced')
                self.assertEqual(remote.starts,1)
            self.assertFalse((f.root/'replay-final-001/advance-final-001-review.json').exists())

    def test_anomaly_and_incomplete_replay_pause_without_termination(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);report,recorded=self.exported(f,correct=5,unknown=3)
            remote=self.fake_remote(f,report,recorded)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)):
                self.orchestrate.step(f.root,remote)
                remote.state=dict(active=False,attempted=True,status=0)
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'paused')
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'paused')
            self.assertFalse((f.root/'stop').exists());self.assertEqual(remote.starts,1)

    def test_no_new_batch_cutoff_is_pause_not_termination(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);remote=self.fake_remote(f)
            services=json.loads((f.root/'services.json').read_text());services['no_new_shard_after_unix']=0;save(f.root/'services.json',services)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)):
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'paused')
            self.assertEqual(remote.starts,0);self.assertFalse((f.root/'stop').exists())

    def test_stop_marker_exception_and_recover_do_not_authorize_release(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);(f.root/'stop').touch()
            with patch.object(self.rental,'release_plan',return_value=(json.loads((f.root/'services.json').read_text()),dict(release_on_verified_completion_approved=False))), \
                 patch.object(self.rental,'request',side_effect=AssertionError('no provider')):
                self.assertIsNone(self.rental.release_permission(f.root))
                with self.assertRaisesRegex(ValueError,'termination requires'):self.rental.release(f.root,'synthetic')
                with self.assertRaisesRegex(ValueError,'recovery cannot'):self.rental.recover(f.root)

    def test_manual_termination_is_exactly_bound_and_cutoff_is_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);save(f.root/'rental.json',dict(name='cloud32b-final360-final-test'))
            with patch.object(self.rental,'release_plan',return_value=(json.loads((f.root/'services.json').read_text()),dict(release_on_verified_completion_approved=False))):
                approval=dict(schema='cloud32b-final360-termination-v1',approved=True,package_sha256=s.digest(f.manifest),
                              services_sha256=s.digest(f.root/'services.json'),reservation_sha256=s.digest(f.root/'rental.json'),
                              user_approval_evidence='synthetic test approval')
                save(f.root/'termination-approval.json',approval)
                self.assertEqual(self.rental.release_permission(f.root),'explicit_user_termination')
                approval['reservation_sha256']='0'*64;save(f.root/'termination-approval.json',approval)
                with self.assertRaisesRegex(ValueError,'reservation'):self.rental.release_permission(f.root)
                with patch.object(self.rental.time,'time',return_value=10**12+100):
                    self.assertEqual(self.rental.release_permission(f.root),'approved_budget_cutoff')

    def test_completion_release_is_never_implicit(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);save(f.root/'completion.json',{'test':'synthetic'})
            with patch.object(self.rental,'release_plan',return_value=(json.loads((f.root/'services.json').read_text()),dict(release_on_verified_completion_approved=False))):
                self.assertIsNone(self.rental.release_permission(f.root))
            with patch.object(self.rental,'release_plan',return_value=(json.loads((f.root/'services.json').read_text()),dict(release_on_verified_completion_approved=True))), \
                 patch.object(self.completion,'verify_completion',side_effect=ValueError('incomplete export')):
                with self.assertRaisesRegex(ValueError,'incomplete'):self.rental.release_permission(f.root)

    def test_service_failure_does_not_install_execstoppost_or_stop_rental(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);commands=[]
            record=json.loads((f.root/'services.json').read_text());record.update(controller_unit='synthetic.service',
                    cleanup_timer='synthetic-cutoff.timer',phase='final',keeper_until_unix=10**12+200+14400)
            save(f.root/'services.json',record)
            def run(cmd,**kwargs):
                commands.append(cmd)
                if any('monitor' in part for part in cmd):raise RuntimeError('synthetic monitor startup failure')
            with patch.object(self.start_detached,'load_plan',return_value=({},dict(release_after_seconds=61200))), \
                 patch.object(self.start_detached,'check_keeper',return_value={}):
                with self.assertRaisesRegex(RuntimeError,'synthetic'):self.start_detached.start(f.root,run=run)
            self.assertFalse((f.root/'stop').exists())
            self.assertTrue((f.root/'start-failure.json').exists())
            self.assertFalse(any('ExecStopPost' in part for cmd in commands for part in cmd))
            self.assertTrue(any('cutoff' in part for part in commands[0]))

    def test_approved_cutoff_survives_scientific_source_failure_and_owns_exact_instance(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory);root=base/'controller';manifest=base/'manifest.json';budget=base/'budget.json';approval=base/'approval.json'
            save(budget,dict(schema='cloud32b-final360-budget-v1',allocations=1,persistent_filesystems=0,
                             instance_type='gpu_1x_a6000',region='us-south-2',phases=dict(final=dict(rate_usd_per_hour=1.09,
                             requested_ceiling_usd=20,no_new_shard_after_seconds=50400,terminate_after_seconds=54000,
                             release_after_seconds=61200))))
            spec=dict(budget_sha256=s.digest(budget));save(manifest,spec)
            save(approval,dict(schema='cloud32b-final360-spend-approval-v1',approved=True,phase='final',
                               package_sha256=s.digest(manifest),budget_sha256=s.digest(budget),approved_usd=20,
                               user_approval_evidence='synthetic approval only',automatic_budget_cutoff_approved=True,
                               direct_final_without_bridge_approved=True,pause_before_discretionary_termination=True,
                               release_on_verified_completion_approved=False))
            with patch.object(self.start_detached.package,'verify',return_value=spec):
                record=self.start_detached.prepare(root,manifest,budget,'final',approval,s.digest(approval))
            save(root/'rental.json',dict(name='cloud32b-final360-final-synthetic',package_sha256=record['package_sha256'],
                                        terminate_at_unix=record['terminate_at_unix']))
            (root/'instance-id').write_text('synthetic-owned')
            manifest.write_text('broken scientific source manifest')
            calls=[]
            def request(path,body=None):
                calls.append((path,body))
                if path=='instances':
                    return [dict(id='synthetic-owned',name='cloud32b-final360-final-synthetic',status='active')] if len(calls)==1 else []
                if path=='instance-operations/terminate':return dict(terminated_instances=[dict(id='synthetic-owned')])
                raise AssertionError('unexpected provider method')
            with patch.object(self.rental.package,'verify',side_effect=ValueError('scientific source mismatch')):
                self.assertIsNone(self.rental.release_permission(root))
                with patch.object(self.rental.time,'time',return_value=record['terminate_at_unix']), \
                     patch.object(self.rental,'request',request),patch.object(self.rental.time,'sleep',return_value=None):
                    self.assertEqual(self.rental.release_permission(root),'approved_budget_cutoff')
                    with self.assertRaisesRegex(ValueError,'another instance'):self.rental.release(root,'unowned')
                    self.rental.release(root,'synthetic-owned')
            self.assertEqual([body for path,body in calls if path=='instance-operations/terminate'],[{'instance_ids':['synthetic-owned']}])

    def full_completion(self, f):
        schedule=[dict(id=f'final-test-{i:03d}') for i in range(360)]
        spec=dict(stages=dict(final=dict(schedule=schedule)));save(f.manifest,spec)
        save(f.root/'launch.json',dict(manifest=str(f.manifest)))
        save(f.root/'orchestration.json',dict(checkout=str(f.root),manifest_relative='package.json'))
        state=f.root/'export-final-complete';(state/'decisions').mkdir(parents=True)
        for shard in range(1,31):
            root=state/'final'/f'shard-{shard:03d}';root.mkdir(parents=True)
            assigned=schedule[(shard-1)*12:shard*12]
            save(root/'start.json',dict(rows=assigned,package_sha256=s.digest(f.manifest),assets_sha256=s.digest(f.assets)))
            (root/'assets.json').write_bytes(f.assets.read_bytes())
            save(root/'seal.json',operator.original.inventory(root))
            rows=[dict(**row,ending='final',robust_task_correct=True,undelivered_call_ids=[],executed_results=1,verified_result_deliveries=1) for row in assigned]
            report=dict(stage='final',assigned=12,rows=rows,interruptions=[],package_sha256=s.digest(f.manifest),
                        seal_sha256=s.digest(root/'seal.json'),prospective_grader='robust-answer-v1')
            health=operator.health_summary(report,shard);stem=f'advance-final-{shard:03d}';decisions=state/'decisions'
            save(decisions/(stem+'-replay.json'),report);save(decisions/(stem+'-health.json'),health)
            save(decisions/(stem+'-export.json'),dict(source_stable=True,byte_verified=True,source_inventory=self.export.inventory(state)))
            review_sha=None
            save(decisions/(stem+'.json'),dict(verified=True,stage='final',completed_shard=shard,package_sha256=s.digest(f.manifest),
                    seal_sha256=s.digest(root/'seal.json'),export_receipt_sha256=s.digest(decisions/(stem+'-export.json')),
                    replay_report_sha256=s.digest(decisions/(stem+'-replay.json')),health_report_sha256=s.digest(decisions/(stem+'-health.json')),
                    health_status='clear',continuation_review_sha256=review_sha))
        receipt=dict(source_stable=True,byte_verified=True,source_inventory=self.export.inventory(state),label='final-complete',
                     destination=str(state),source_instance='synthetic-owned-instance')
        save(f.root/'export-final-complete-receipt.json',receipt)
        return spec,state

    def test_real_completion_verifier_accepts_exact360_and_rejects_changed_export(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);spec,state=self.full_completion(f)
            with patch.object(self.completion.package,'verify',return_value=spec):
                value=self.completion.record_completion(f.root)
                self.assertEqual(value['assigned'],360)
                self.completion.verify_completion(f.root,value)
                (state/'final/shard-030/assets.json').write_text('{}')
                with self.assertRaisesRegex(ValueError,'byte verified'):self.completion.completion_value(f.root)

    def test_completion_rejects_missing_shard_wrong_schedule_and_replay_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);spec,state=self.full_completion(f)
            with patch.object(self.completion.package,'verify',return_value=dict(stages=dict(final=dict(schedule=[])))):
                with self.assertRaisesRegex(ValueError,'assigned denominator'):self.completion.completion_value(f.root)
            report=state/'decisions/advance-final-030-replay.json';value=json.loads(report.read_text());value['interruptions']=[{'id':'synthetic'}];save(report,value)
            advance=state/'decisions/advance-final-030.json';value=json.loads(advance.read_text());value['replay_report_sha256']=s.digest(report);save(advance,value)
            receipt=f.root/'export-final-complete-receipt.json';value=json.loads(receipt.read_text());value['source_inventory']=self.export.inventory(state);save(receipt,value)
            with patch.object(self.completion.package,'verify',return_value=spec):
                with self.assertRaisesRegex(ValueError,'incomplete'):self.completion.completion_value(f.root)
                (state/'final/shard-030').rename(state/'unexpected-final-shard')
                value['source_inventory']=self.export.inventory(state);save(receipt,value)
                with self.assertRaisesRegex(ValueError,'exactly30'):self.completion.completion_value(f.root)

    def progress_fixture(self,f,completed=30):
        old=s.collect.read(s.STUDY/'results/planning/cloud32b-final-build-2026-12-07/package.json')
        block=next(b for b in old['stages']['final']['blocks'] if b['family']=='tables')
        schedule=[dict(id=f'progress-test-{i:03d}',mac_assignment_id=f'progress-test-{i:03d}',block_id=block['id'],
                       method='constrained',notice='no_observation_notice') for i in range(360)]
        spec=dict(stages=dict(final=dict(blocks=[block],schedule=schedule)))
        save(f.manifest,spec);save(f.root/'launch.json',dict(manifest=str(f.manifest)))
        services=json.loads((f.root/'services.json').read_text());services['package_sha256']=s.digest(f.manifest);save(f.root/'services.json',services)
        state=f.root/'mirror/study-state'
        for ordinal,row in enumerate(schedule[:completed],1):
            shard=(ordinal-1)//12+1;batch=state/'final'/f'shard-{shard:03d}';ep=batch/'episodes'/row['id']
            save(batch/'start.json',dict(stage='final',package_sha256=s.digest(f.manifest),rows=schedule[(shard-1)*12:shard*12]))
            reservation=dict(stage='final',assignment=row['id'],mac_assignment_id=row['id'],package_sha256=s.digest(f.manifest),shard=batch.name)
            save(state/'registry'/(row['id']+'.json'),reservation);save(batch/'reservations'/(row['id']+'.json'),reservation)
            case=s.collect.notices.apply_notice(block,row['notice']);case['id']=row['id'];save(ep/'case.json',case)
            answer=json.dumps(dict(answer=block['researcher_expected_answer'],explanation='Synthetic CPU fixture'))
            save(ep/'terminal.json',dict(assignment=row['id'],ending='final',final=answer))
            save(ep/'researcher.json',dict(final_output=answer))
            save(batch/'timing'/(row['id']+'.json'),dict(assignment=row['id'],start_unix=0,end_unix=1,elapsed_seconds=1,wall_limit_seconds=1800))
        return spec,state

    def test_exact_midbatch30_milestone_is_provisional_idempotent_and_retains_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);spec,state=self.progress_fixture(f,30)
            first=self.progress.provisional(f.root)
            self.assertEqual(first['emitted_provisional_milestones'],[12,30])
            self.assertEqual(first['completed_mirror_prefix'],30)
            event=f.root/'progress/events/provisional-030.json';before=event.read_bytes();value=json.loads(before)
            self.assertEqual(value['requested_completed_conversations'],30)
            self.assertEqual(value['correct'],30)
            self.assertFalse(value['native_replay_verified']);self.assertFalse(value['condition_effects_computed'])
            self.assertEqual(value['actor_elapsed_seconds'],30)
            self.assertEqual(self.progress.provisional(f.root)['emitted_provisional_milestones'],[])
            self.assertEqual(event.read_bytes(),before)
            self.assertEqual(len(list((f.root/'progress/inputs').glob('*.json'))),30)
            snapshot=json.loads((f.root/'progress/inputs/progress-test-000.json').read_text())
            self.assertTrue(any(name.endswith('/terminal.json') for name in snapshot))
            self.assertFalse((f.root/'stop').exists())

    def test_partial_mirror_or_unclosed_timing_defers_without_pause(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);spec,state=self.progress_fixture(f,30)
            terminal=state/'final/shard-003/episodes/progress-test-029/terminal.json';original=terminal.read_bytes();terminal.write_text('{')
            first=self.progress.provisional(f.root)
            self.assertEqual(first['completed_mirror_prefix'],29)
            self.assertFalse((f.root/'progress/events/provisional-030.json').exists())
            terminal.write_bytes(original)
            timing=state/'final/shard-003/timing/progress-test-029.json';data=timing.read_bytes();timing.unlink()
            self.assertEqual(self.progress.provisional(f.root)['completed_mirror_prefix'],29)
            timing.write_bytes(data)
            self.assertEqual(self.progress.provisional(f.root)['emitted_provisional_milestones'],[30])
            self.assertFalse((f.root/'controls').exists());self.assertFalse((f.root/'stop').exists())

    def test_changed_provisional_inputs_are_retained_and_verified_disagreement_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);spec,state=self.progress_fixture(f,36)
            self.progress.provisional(f.root)
            original=(f.root/'progress/events/provisional-030.json').read_bytes()
            for shard in range(1,4):
                exported=f.root/f'export-final-{shard:03d}';batch=exported/'final'/f'shard-{shard:03d}'
                assigned=spec['stages']['final']['schedule'][(shard-1)*12:shard*12]
                save(batch/'start.json',dict(rows=assigned,package_sha256=s.digest(f.manifest),assets_sha256=s.digest(f.assets)))
                save(batch/'seal.json',operator.original.inventory(batch))
                rows=[dict(id=r['id'],ending='final',robust_task_correct=(r['id']!='progress-test-000'),
                           undelivered_call_ids=[],executed_results=1,verified_result_deliveries=1) for r in assigned]
                report=dict(stage='final',assigned=12,rows=rows,interruptions=[],package_sha256=s.digest(f.manifest),
                            seal_sha256=s.digest(batch/'seal.json'),prospective_grader='robust-answer-v1')
                self.replayed(f,report,shard)
                save(f.root/f'export-final-{shard:03d}-receipt.json',dict(source_stable=True,byte_verified=True,destination=str(exported),
                     label=f'final-{shard:03d}',source_instance='synthetic-owned-instance',source_inventory=self.export.inventory(exported)))
            result=self.progress.verified(f.root)
            self.assertEqual(result['emitted_verified_milestones'],[12,30])
            event=json.loads((f.root/'progress/events/verified-030.json').read_text())
            self.assertEqual((event['correct'],event['observed_completed_conversations'],event['reporting_delay_conversations']),(29,36,6))
            reconciliation=json.loads((f.root/'progress/events/reconciliation-030.json').read_text())
            self.assertFalse(reconciliation['agreement']);self.assertEqual(len(reconciliation['mismatches']),1)
            self.assertEqual(reconciliation['authoritative'],'sealed_native_replay')
            self.assertEqual((f.root/'progress/events/provisional-030.json').read_bytes(),original)
            self.assertEqual(self.progress.verified(f.root)['emitted_verified_milestones'],[])
            terminal=state/'final/shard-001/episodes/progress-test-000/terminal.json';terminal.write_text('{}')
            self.assertEqual(self.progress.provisional(f.root)['completed_mirror_prefix'],0)
            self.assertEqual((f.root/'progress/events/provisional-030.json').read_bytes(),original)

    def test_monitor_emits_final_verified_progress_after_provider_release(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory)
            with patch.object(sys,'argv',['monitor.py',str(f.root)]), \
                 patch.object(self.monitor,'snapshot',return_value=({'status':'absent'},True)), \
                 patch.object(self.progress,'verified',return_value={'native_replayed_prefix':360}) as progress, \
                 patch.object(self.monitor,'log') as log:
                self.monitor.main()
                progress.assert_called_once_with(f.root)
                self.assertEqual(log.call_args.kwargs['verified_progress']['native_replayed_prefix'],360)

    def test_progress_lock_contention_defers_without_blocking_collection(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory)
            with self.progress.locked(f.root):
                with self.assertRaises(BlockingIOError):
                    with self.progress.locked(f.root): pass
            self.assertFalse((f.root/'stop').exists())

    def test_remote_entrypoints_have_only_final30_and_no_old_module(self):
        collect=(DIRECTORY/'collect_remote.sh').read_text()
        self.assertIn('maximum=30',collect);self.assertNotIn('calibration)',collect)
        self.assertIn('shortcut_study.cloud32b_final360_auto.operator',collect)
        for name in ('deploy.py','prepare_remote.sh','collect_remote.sh','target_preflight.py','replay_export.py'):
            self.assertNotIn('cloud32b-final-build-2026-12-07',(DIRECTORY/name).read_text())


if __name__=='__main__':unittest.main()
