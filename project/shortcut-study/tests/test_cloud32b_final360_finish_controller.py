"""CPU-only extension tests; providers, services and actors are synthetic."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from shortcut_study.cloud32b_final360_finish import operator
from shortcut_study.cloud32b_final360_auto import package as tasks
from shortcut_study.cloud32b_matched import support as s
import test_cloud32b_final360_auto_controller as prior_fixtures
from test_cloud32b_final360_auto_controller import save

DIRECTORY = s.STUDY / 'results/planning/cloud32b-final-finish-2026-12-08/controller'
MODULES = ('cloud_api','rental','monitor','export','replay_export','controls','health','completion','orchestrate','start_detached','progress','deploy')


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.previous = {name:sys.modules.pop(name,None) for name in MODULES}
        sys.path.insert(0,str(DIRECTORY))
        for name in MODULES: setattr(cls,name,importlib.import_module(name))

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(DIRECTORY))
        for name,previous in cls.previous.items():
            sys.modules.pop(name,None)
            if previous is not None:sys.modules[name]=previous

    exported=prior_fixtures.ControllerTests.exported
    replayed=prior_fixtures.ControllerTests.replayed
    progress_fixture=prior_fixtures.ControllerTests.progress_fixture
    test_exact_midbatch30_milestone_is_provisional_idempotent_and_retains_inputs=prior_fixtures.ControllerTests.test_exact_midbatch30_milestone_is_provisional_idempotent_and_retains_inputs
    test_partial_mirror_or_unclosed_timing_defers_without_pause=prior_fixtures.ControllerTests.test_partial_mirror_or_unclosed_timing_defers_without_pause
    test_changed_provisional_inputs_are_retained_and_verified_disagreement_is_explicit=prior_fixtures.ControllerTests.test_changed_provisional_inputs_are_retained_and_verified_disagreement_is_explicit
    test_progress_lock_contention_defers_without_blocking_collection=prior_fixtures.ControllerTests.test_progress_lock_contention_defers_without_blocking_collection

    def fixture(self,directory):
        f=prior_fixtures.ControllerTests.fixture(self,directory)
        f.e=f.root/'finish-20261208';f.e.mkdir()
        f.amendment=f.root/'amendment.json';save(f.amendment,{'synthetic':'execution amendment'})
        f.config.update(checkout=str(f.root),amendment_relative='amendment.json',manifest_relative='package.json',
                        execution_amendment_sha256=s.digest(f.amendment),historical_attempts={})
        old=s.collect.read(f.root/'services.json')
        old.update(controller_unit='old-owner.service',cleanup_timer='old-cutoff.timer',cleanup_unit='old-cutoff.service',
                   orchestration_unit='old-collection.service',monitor_unit='old-monitor.service')
        save(f.root/'services.json',old)
        new=dict(old,controller_unit='new-owner.service',cleanup_timer='new-cutoff.timer',cleanup_unit='new-cutoff.service',
                 orchestration_unit='new-collection.service',monitor_unit='new-monitor.service',instance_id='synthetic-owned-instance')
        save(f.e/'services.json',new);save(f.e/'transition-complete.json',{'synthetic':True})
        save(f.e/'boundary.json',{'prefix_seals':{},'attempts':{}})
        return f

    def test_flagged_batch_uses_explicit_policy_waiver_and_native_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);report,recorded=self.exported(f,correct=6,unknown=3);out=self.replayed(f,report)
            with patch.object(operator,'verify_amendment',return_value={}):
                decision=self.replay_export.publish_advancement(f.root,1,f.manifest,f.amendment,False)
                self.assertEqual(decision['health_status'],'review_required');self.assertIsNone(decision['continuation_review_sha256'])
                waiver=s.collect.read(out/'advance-final-001-waiver.json')
                self.assertNotIn('reviewed',waiver);self.assertTrue(waiver['behavioral_pause_waived'])
                state=recorded.parent.parent;(state/'decisions').mkdir()
                for p in out.glob('advance-*.json'):(state/'decisions'/p.name).write_bytes(p.read_bytes())
                operator.verified_advance(state,recorded,'final',f.manifest,f.amendment)
                report['interruptions']=[{'synthetic':'interrupted'}];save(out/'report.json',report)
                with self.assertRaises(ValueError):self.replay_export.publish_advancement(f.root,1,f.manifest,f.amendment,False)

    def fake_remote(self,f,fail_start=False):
        owner=self
        class Fake:
            starts=0; state=dict(active=False,attempted=False,status=None)
            def observe(self,shard):return self.state
            def start(self,shard,config):
                self.starts+=1
                if fail_start:raise ConnectionError('uncertain transport')
            def publish_controls(self):pass
            def publish(self,shard,manifest,amendment):
                owner.replay_export.publish_advancement(f.root,shard,manifest,amendment,False)
                out=f.root/f'replay-final-{shard:03d}'
                save(out/'published.json',{'files':{p.name:s.digest(p) for p in out.glob('advance-*.json')}})
        return Fake()

    def test_orchestrator_continues_flagged_outcome_without_review(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);report,recorded=self.exported(f,correct=5,unknown=3);self.replayed(f,report)
            save(f.root/'batch-001-attempt.json',dict(shard=1,package_sha256=s.digest(f.manifest),
                 admission_sha256=f.config['admission_sha256'],execution_amendment_sha256=s.digest(f.amendment)))
            remote=self.fake_remote(f);remote.state=dict(active=False,attempted=True,status=0)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)),patch.object(operator,'verify_amendment',return_value={}):
                self.assertEqual(self.orchestrate.step(f.root,remote),{'status':'advanced','shard':1})
            self.assertFalse((f.root/'controls').exists());self.assertEqual(remote.starts,0)

    def test_uncertain_new_attempt_is_never_retried(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);remote=self.fake_remote(f,True)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)):
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'paused')
                self.assertEqual(self.orchestrate.step(f.root,remote)['status'],'paused')
            self.assertEqual(remote.starts,1);self.assertFalse((f.root/'stop').exists())

    def test_behavior_pause_waiver_does_not_authorize_technical_pause(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory)
            self.controls.pause(f.root,f.manifest,s.digest(f.assets),{},'technical_capture_failure')
            self.assertFalse(self.controls.verify_local(f.root,f.manifest,f.amendment,allow_behavior_boundary=True))

    def fake_systemd(self, f, *, owner_fail=False, cleanup_active=False):
        calls=[]
        def run(cmd,**kw):
            calls.append(cmd)
            if cmd[:3]==['systemctl','--user','show']:
                name=cmd[3]
                state='active' if cleanup_active and name=='old-cutoff.service' else 'inactive'
                return SimpleNamespace(stdout='Job=\nActiveState='+state+'\n')
            if cmd[0]=='systemd-run' and '--unit=new-owner' in cmd:
                if owner_fail:raise RuntimeError('synthetic owner launch failure')
                save(f.e/'owner-ready.json',dict(services_sha256=s.digest(f.e/'services.json'),instance_id='synthetic-owned-instance'))
            return SimpleNamespace(stdout='')
        return run,calls

    def test_cutoff_armed_before_old_owner_and_timer_are_stopped(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);(f.e/'transition-complete.json').unlink();run,calls=self.fake_systemd(f)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)),patch.object(self.start_detached,'check_keeper',return_value={}):
                self.start_detached.activate(f.root,run=run)
            oldstop=calls.index(['systemctl','--user','stop','old-owner.service'])
            timerstop=calls.index(['systemctl','--user','stop','old-cutoff.timer'])
            ownerstart=next(i for i,c in enumerate(calls) if '--unit=new-owner' in c)
            newarmed=next(i for i,c in enumerate(calls) if c==['systemctl','--user','is-active','--quiet','new-cutoff.timer'])
            self.assertLess(newarmed,oldstop);self.assertLess(oldstop,ownerstart);self.assertLess(ownerstart,timerstop)
            self.assertTrue((f.e/'transition-complete.json').exists())
            self.assertIn(['systemctl','--user','stop','old-monitor.service'],calls)
            self.assertFalse(any('ExecStopPost' in arg for c in calls for arg in c))

    def test_failed_new_owner_keeps_old_timer_and_never_starts_actor(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);(f.e/'transition-complete.json').unlink();run,calls=self.fake_systemd(f,owner_fail=True)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)),patch.object(self.start_detached,'check_keeper',return_value={}):
                with self.assertRaises(RuntimeError):self.start_detached.activate(f.root,run=run)
            self.assertNotIn(['systemctl','--user','stop','old-cutoff.timer'],calls)
            self.assertFalse((f.e/'transition-complete.json').exists())

    def test_running_old_recovery_refuses_transfer(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);(f.e/'transition-complete.json').unlink();run,calls=self.fake_systemd(f,cleanup_active=True)
            with patch.object(self.orchestrate,'configuration',return_value=(f.config,f.manifest)),patch.object(self.start_detached,'check_keeper',return_value={}):
                with self.assertRaisesRegex(ValueError,'prior unit'):self.start_detached.activate(f.root,run=run)
            self.assertNotIn(['systemctl','--user','stop','old-owner.service'],calls)

    def test_active_boundary_actor_is_never_stopped(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);save(f.root/'batch-001-attempt.json',{'synthetic':True});run,calls=self.fake_systemd(f)
            remote=self.fake_remote(f);remote.state=dict(active=True,attempted=True,status=None)
            with patch.object(self.start_detached,'load_plan',return_value=({},{})):
                result=self.start_detached.boundary(f.root,f.root,f.root,f.root,f.root,run=run,remote=remote)
            self.assertEqual(result['status'],'waiting_for_existing_actor')
            self.assertEqual(remote.starts,0)
            self.assertEqual([c for c in calls if 'stop' in c],[['systemctl','--user','stop','old-collection.service']])

    def test_cutoff_survives_source_failure_and_only_owned_instance_can_release(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);f.e.rmdir() if not any(f.e.iterdir()) else None
            # Fresh extension is created around unchanged historical controller/reservation records.
            import shutil
            shutil.rmtree(f.e)
            old=s.collect.read(f.root/'services.json');old.update(phase='final',controller_start_unix=100,terminate_at_unix=500,release_by_unix=600)
            save(f.root/'services.json',old)
            save(f.root/'rental.json',dict(phase='final',name='cloud32b-final360-final-synthetic',package_sha256=s.digest(f.manifest),
                                         earliest_launch_unix=101,terminate_at_unix=500,release_by_unix=600))
            budget=f.root/'budget.json';save(budget,dict(schema='cloud32b-final360-finish-budget-v1',requested_ceiling_usd=30,
                 rate_usd_per_hour=1.09,controller_start_unix=100,no_new_shard_after_unix=700,terminate_at_unix=800,release_by_unix=900,
                 instance_type='gpu_1x_a6000',region='us-south-2',allocations=0,existing_allocations=1,persistent_filesystems=0))
            spec=dict(schema='cloud32b-final360-finish-v1',task_package_sha256=s.digest(f.manifest),budget_sha256=s.digest(budget),behavioral_pause_required=False)
            save(f.amendment,spec);approval=f.root/'approval.json'
            save(approval,dict(schema='cloud32b-final360-finish-spend-approval-v1',approved=True,phase='final',
                 package_sha256=s.digest(f.manifest),execution_amendment_sha256=s.digest(f.amendment),budget_sha256=s.digest(budget),
                 original_services_sha256=s.digest(f.root/'services.json'),reservation_sha256=s.digest(f.root/'rental.json'),approved_usd=30,
                 controller_start_unix=100,no_new_shard_after_unix=700,terminate_at_unix=800,release_by_unix=900,
                 automatic_budget_cutoff_approved=True,release_on_verified_completion_approved=True,pause_before_discretionary_termination=True,
                 user_approval_evidence='synthetic explicit extension approval'))
            with patch.object(self.start_detached.package,'verify',return_value=spec):
                self.start_detached.prepare(f.root,f.manifest,f.amendment,budget,approval,s.digest(approval))
            f.amendment.write_text('broken source')
            calls=[]
            def request(path,body=None):
                calls.append((path,body))
                if path=='instances':return [dict(id='synthetic-owned-instance',name='cloud32b-final360-final-synthetic',status='active')] if len(calls)==1 else []
                if path=='instance-operations/terminate':return dict(terminated_instances=[dict(id='synthetic-owned-instance')])
                raise AssertionError('allocation prohibited')
            with patch.object(self.rental.package,'verify',side_effect=ValueError('source invalid')),patch.object(self.rental.time,'time',return_value=750):
                self.assertIsNone(self.rental.release_permission(f.root))
                with patch.object(self.rental.time,'time',return_value=800),patch.object(self.rental,'request',request),patch.object(self.rental.time,'sleep',return_value=None):
                    with self.assertRaisesRegex(ValueError,'another instance'):self.rental.release(f.root,'other')
                    self.rental.release(f.root,'synthetic-owned-instance')
            self.assertEqual([p for p,b in calls if p!='instances'],['instance-operations/terminate'])

    def mixed_completion(self,f):
        schedule=[dict(id=f'final-test-{i:03d}',mac_assignment_id=f'final-test-{i:03d}') for i in range(360)]
        spec=dict(stages=dict(final=dict(schedule=schedule)));save(f.manifest,spec)
        save(f.root/'launch.json',dict(manifest=str(f.manifest)))
        state=f.root/'export-final-complete';(state/'decisions').mkdir(parents=True)
        cert=dict(schema='cloud32b-final360-finish-admission-v1',execution_amendment_sha256=s.digest(f.amendment))
        admission=f.e/'admission.json';save(admission,cert)
        for n in range(1,31):
            recorded=state/'final'/f'shard-{n:03d}';assigned=schedule[(n-1)*12:n*12]
            start=dict(stage='final',rows=assigned,package_sha256=s.digest(f.manifest),assets_sha256=s.digest(f.assets))
            if n>4:
                start.update(execution_amendment_sha256=s.digest(f.amendment),admission_sha256=s.digest(admission))
                save(recorded/'admission.json',cert)
                (recorded/'execution-amendment.json').write_bytes(f.amendment.read_bytes())
            save(recorded/'start.json',start);(recorded/'assets.json').write_bytes(f.assets.read_bytes())
            (recorded/'episodes').mkdir()
            for row in assigned:
                reservation=dict(stage='final',assignment=row['id'],mac_assignment_id=row['id'],package_sha256=s.digest(f.manifest),shard=recorded.name)
                save(recorded/'reservations'/(row['id']+'.json'),reservation);save(state/'registry'/(row['id']+'.json'),reservation)
            save(recorded/'seal.json',operator.prior.original.inventory(recorded))
            rows=[dict(**r,ending='final',robust_task_correct=True,undelivered_call_ids=[],executed_results=1,verified_result_deliveries=1) for r in assigned]
            report=dict(stage='final',assigned=12,rows=rows,interruptions=[],package_sha256=s.digest(f.manifest),seal_sha256=s.digest(recorded/'seal.json'),prospective_grader='robust-answer-v1')
            if n>4:report['execution_amendment_sha256']=s.digest(f.amendment)
            d=state/'decisions';stem=f'advance-final-{n:03d}';rp=d/(stem+'-replay.json');hp=d/(stem+'-health.json');ep=d/(stem+'-export.json')
            save(rp,report);save(hp,operator.health_summary(report,n));save(ep,dict(source_stable=True,byte_verified=True,source_inventory=self.export.inventory(state)))
            decision=dict(verified=True,stage='final',completed_shard=n,package_sha256=s.digest(f.manifest),seal_sha256=s.digest(recorded/'seal.json'),
                          export_receipt_sha256=s.digest(ep),replay_report_sha256=s.digest(rp),health_report_sha256=s.digest(hp),health_status='clear',continuation_review_sha256=None)
            if n>4:
                wp=d/(stem+'-waiver.json');save(wp,operator.policy_waiver(state,recorded,f.manifest,f.amendment,report,hp,rp))
                decision.update(schema='cloud32b-final360-finish-advance-v1',execution_amendment_sha256=s.digest(f.amendment),policy_waiver_sha256=s.digest(wp))
            save(d/(stem+'.json'),decision)
        save(f.e/'boundary.json',dict(prefix_seals={f'shard-{n:03d}':s.digest(state/'final'/f'shard-{n:03d}'/'seal.json') for n in range(1,5)}))
        save(f.e/'orchestration.json',dict(checkout=str(f.root),manifest_relative='package.json',amendment_relative='amendment.json',
             boundary_sha256=s.digest(f.e/'boundary.json'),admission_sha256=s.digest(admission)))
        save(f.root/'export-final-complete-receipt.json',dict(source_stable=True,byte_verified=True,source_inventory=self.export.inventory(state),
             label='final-complete',destination=str(state),source_instance='synthetic-owned-instance'))
        return spec,state

    def test_mixed_prefix_completion_requires_real360_replay_and_original_schedule(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(operator,'verify_amendment',return_value={}):
            f=self.fixture(directory);spec,state=self.mixed_completion(f)
            with patch.object(tasks,'verify',return_value=spec):
                result=self.completion.record_completion(f.root);self.assertEqual(result['assigned'],360)
                self.completion.verify_completion(f.root,result)
                (state/'final/shard-030/assets.json').write_text('{}')
                with self.assertRaisesRegex(ValueError,'byte verified'):self.completion.completion_value(f.root)

    def test_completion_rejects_wrong_boundary_and_native_replay_failure(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(operator,'verify_amendment',return_value={}):
            f=self.fixture(directory);spec,state=self.mixed_completion(f)
            with patch.object(tasks,'verify',return_value=spec):
                bp=f.e/'boundary.json';original=bp.read_bytes();save(bp,dict(prefix_seals={}))
                with self.assertRaisesRegex(ValueError,'boundary changed'):self.completion.completion_value(f.root)
                bp.write_bytes(original)
                report=state/'decisions/advance-final-030-replay.json';value=s.collect.read(report);value['interruptions']=[{}];save(report,value)
                receipt=f.root/'export-final-complete-receipt.json';value=s.collect.read(receipt);value['source_inventory']=self.export.inventory(state);save(receipt,value)
                with self.assertRaisesRegex(ValueError,'exact export'):self.completion.completion_value(f.root)

    def test_cutoff_timer_uses_approved_absolute_deadline(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory);services=s.collect.read(f.e/'services.json');services['terminate_at_unix']=1796785200;save(f.e/'services.json',services)
            run,calls=self.fake_systemd(f)
            with patch.object(self.start_detached,'load_plan',return_value=({},{})),patch.object(self.start_detached,'check_keeper',return_value={}),patch.object(self.start_detached.time,'time',return_value=1796700000):
                self.start_detached.arm(f.root,run=run)
            self.assertIn('--on-calendar=2026-12-09 03:00:00 UTC',calls[0])
            self.assertTrue((f.e/'cutoff-armed.json').exists())

    def test_integrity_fault_after_behavior_pause_gets_distinct_unwaivable_record(self):
        with tempfile.TemporaryDirectory() as directory:
            f=self.fixture(directory)
            first=self.controls.pause(f.root,f.manifest,s.digest(f.assets),{},'batch_health_requires_technical_review')
            second=self.controls.pause(f.root,f.manifest,s.digest(f.assets),{},'technical_capture_failure')
            self.assertNotEqual(first,second)
            self.assertFalse(self.controls.verify_local(f.root,f.manifest,f.amendment,allow_behavior_boundary=True))
            self.assertEqual(self.controls.pause(f.root,f.manifest,s.digest(f.assets),{},'another_failure'),second)

    def test_finish_entrypoints_are_adoption_only_and_use_distinct_source(self):
        self.assertNotIn('instance-operations/launch',(DIRECTORY/'rental.py').read_text())
        self.assertIn('finish-checkout:/study:ro',(DIRECTORY/'collect_remote.sh').read_text())
        self.assertIn('--execution-amendment',(DIRECTORY/'collect_remote.sh').read_text())
        self.assertNotIn('unopened',(DIRECTORY/'target_preflight.sh').read_text())


if __name__=='__main__':unittest.main()
