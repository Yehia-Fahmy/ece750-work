"""CPU contracts for cross-version continuation; no provider or model requests."""
import json
from contextlib import contextmanager
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_cloud32b_final360_auto_runtime as historical_fixtures
from shortcut_study.cloud32b_final360_finish import operator, runtime
from shortcut_study.cloud32b_matched import support as s


class FinishRuntimeTests(unittest.TestCase):
    fixture = historical_fixtures.RuntimeTests.fixture
    report = staticmethod(historical_fixtures.RuntimeTests.report)
    advance_fixture = historical_fixtures.RuntimeTests.advance_fixture

    def amendment(self, f):
        path = f.root / 'execution-amendment.json'
        value = dict(schema='cloud32b-final360-finish-v1',
                     task_package_sha256=s.digest(f.manifest), behavioral_pause_required=False)
        path.write_text(json.dumps(value))
        return path, value

    def extension_fixture(self, f):
        amendment, spec = self.amendment(f)
        budget = f.root / 'finish-budget.json'; services = f.root / 'original-services.json'
        reservation = f.root / 'rental.json'; approval = f.root / 'extension-approval.json'
        plan = dict(schema='cloud32b-final360-finish-budget-v1', requested_ceiling_usd=30,
                    rate_usd_per_hour=1.09, controller_start_unix=1796698218.1133258,
                    no_new_shard_after_unix=1796781600, terminate_at_unix=1796785200,
                    release_by_unix=1796792400, instance_type='gpu_1x_a6000', region='us-south-2',
                    allocations=0, existing_allocations=1, persistent_filesystems=0)
        budget.write_text(json.dumps(plan))
        spec.update(budget_sha256=s.digest(budget), policy_sha256='e' * 64)
        amendment.write_text(json.dumps(spec))
        original = dict(phase='final', package_sha256=s.digest(f.manifest),
                        controller_start_unix=plan['controller_start_unix'],
                        terminate_at_unix=plan['controller_start_unix'] + 15 * 3600,
                        release_by_unix=plan['controller_start_unix'] + 17 * 3600)
        services.write_text(json.dumps(original))
        rental = dict(phase='final', name='cloud32b-final360-final-synthetic', package_sha256=s.digest(f.manifest),
                      earliest_launch_unix=plan['controller_start_unix'] + 60,
                      terminate_at_unix=original['terminate_at_unix'], release_by_unix=original['release_by_unix'])
        reservation.write_text(json.dumps(rental))
        fields = ('controller_start_unix', 'no_new_shard_after_unix', 'terminate_at_unix', 'release_by_unix')
        receipt = dict(schema='cloud32b-final360-finish-spend-approval-v1', approved=True, phase='final',
                       package_sha256=s.digest(f.manifest), execution_amendment_sha256=s.digest(amendment),
                       budget_sha256=s.digest(budget), original_services_sha256=s.digest(services),
                       reservation_sha256=s.digest(reservation), approved_usd=30,
                       automatic_budget_cutoff_approved=True, release_on_verified_completion_approved=True,
                       pause_before_discretionary_termination=True,
                       user_approval_evidence='Synthetic extension approval; never valid for a live rental',
                       **{k: plan[k] for k in fields})
        approval.write_text(json.dumps(receipt))
        return SimpleNamespace(**locals())

    def approved_extension(self, f, e, **kwargs):
        return runtime.approved_budget(e.approval, s.digest(e.approval), f.manifest, e.budget,
                                       'final', e.amendment, e.services, e.reservation, **kwargs)

    def test_extension_requires_new_approval_exact_deadlines_and_total_inclusive_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); e = self.extension_fixture(f)
            with patch.object(operator.package, 'verify', return_value=e.spec):
                result = self.approved_extension(f, e)
                self.assertGreater(result['inclusive_release_cost_usd'], 28)
                self.assertLess(result['inclusive_release_cost_usd'], 30)
                for changes in ({'schema': 'cloud32b-final360-spend-approval-v1'}, {'approved': False},
                                {'approved_usd': 25}, {'terminate_at_unix': e.plan['terminate_at_unix'] + 1},
                                {'release_by_unix': None}, {'automatic_budget_cutoff_approved': False},
                                {'original_services_sha256': 'f' * 64}, {'reservation_sha256': 'f' * 64}):
                    e.approval.write_text(json.dumps(dict(e.receipt, **changes)))
                    with self.assertRaises(ValueError): self.approved_extension(f, e)

    def test_extension_cannot_reset_clock_even_with_matching_new_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); e = self.extension_fixture(f)
            e.plan['controller_start_unix'] += 3600
            e.budget.write_text(json.dumps(e.plan))
            e.spec['budget_sha256'] = s.digest(e.budget); e.amendment.write_text(json.dumps(e.spec))
            e.receipt.update(controller_start_unix=e.plan['controller_start_unix'], budget_sha256=s.digest(e.budget),
                             execution_amendment_sha256=s.digest(e.amendment))
            e.approval.write_text(json.dumps(e.receipt))
            with patch.object(operator.package, 'verify', return_value=e.spec):
                with self.assertRaisesRegex(ValueError, 'reset'):
                    self.approved_extension(f, e)

    def test_retained_release_authority_survives_source_failure_without_relaxing_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); e = self.extension_fixture(f)
            with patch.object(operator.package, 'verify', side_effect=ValueError('scientific tree unavailable')):
                with self.assertRaisesRegex(ValueError, 'unavailable'):
                    self.approved_extension(f, e)
                result = self.approved_extension(f, e, verify_sources=False)
                self.assertEqual(result['controller_start_unix'], e.plan['controller_start_unix'])
                e.approval.write_text(json.dumps(dict(e.receipt, approved=False)))
                with self.assertRaisesRegex(ValueError, 'approval'):
                    self.approved_extension(f, e, verify_sources=False)

    def old_prefix_and_admission(self, f, e):
        root = f.state / 'final/shard-001'
        (root / 'reservations').mkdir(parents=True); (root / 'episodes').mkdir()
        for row in f.spec['stages']['final']['schedule'][:12]:
            operator.prior.original.reserve(f.state, root, 'final', row, s.digest(f.manifest))
        s.collect.save(root / 'start.json', dict(stage='final', rows=f.spec['stages']['final']['schedule'][:12],
                       package_sha256=s.digest(f.manifest), assets_sha256=s.digest(f.assets)))
        s.collect.save(root / 'seal.json', operator.prior.original.inventory(root))
        cert = dict(f.cert, schema='cloud32b-final360-finish-admission-v1',
                    execution_amendment_sha256=s.digest(e.amendment), execution_policy_sha256=e.spec['policy_sha256'],
                    budget_sha256=s.digest(e.budget), behavioral_pause_required=False,
                    spend_approval_path=str(e.approval), spend_approval_sha256=s.digest(e.approval),
                    budget_path=str(e.budget), original_services_path=str(e.services),
                    original_services_sha256=s.digest(e.services), reservation_path=str(e.reservation),
                    reservation_sha256=s.digest(e.reservation), migration_prefix_seals=operator.prefix_seals(f.state, 1),
                    **{k: e.plan[k] for k in ('controller_start_unix', 'no_new_shard_after_unix',
                                             'terminate_at_unix', 'release_by_unix')})
        approval = f.root / 'finish-admission.json'; approval.write_text(json.dumps(cert))
        return SimpleNamespace(**locals())

    def test_admission_binds_original_tasks_and_exact_migration_prefix(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); e = self.extension_fixture(f)
            a = self.old_prefix_and_admission(f, e)
            with patch.object(operator.package, 'verify', return_value=e.spec), \
                 patch.object(operator.prior, 'retained_calibration_decision', return_value={'accepted': True}), \
                 patch.object(runtime.time, 'time', return_value=e.plan['controller_start_unix'] + 600):
                self.assertEqual(operator.admission(a.approval, s.digest(a.approval), f.manifest, f.assets,
                                                    f.state, 'final', f.spec, e.amendment), a.cert)
                for changes in ({'migration_prefix_seals': {'shard-001': 'f' * 64}},
                                {'execution_amendment_sha256': 'f' * 64},
                                {'package_sha256': s.digest(e.amendment)},
                                {'controller_start_unix': e.plan['controller_start_unix'] + 1}):
                    a.approval.write_text(json.dumps(dict(a.cert, **changes)))
                    with self.assertRaises(ValueError):
                        operator.admission(a.approval, s.digest(a.approval), f.manifest, f.assets,
                                           f.state, 'final', f.spec, e.amendment)

    def test_new_collect_preserves_actor_inputs_and_never_retries_an_uncertain_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); e = self.extension_fixture(f)
            a = self.old_prefix_and_admission(f, e); calls = []
            @contextmanager
            def owned(*_): yield SimpleNamespace(timeout_seconds=600), lambda: None
            def actor(block, row, ep, respond, check, timeout):
                calls.append((block, row, respond, timeout)); ep.mkdir()
                raise TimeoutError('synthetic uncertain first exchange')
            with patch.object(operator.package, 'verify', return_value=e.spec), \
                 patch.object(operator.tasks, 'verify', return_value=f.spec), \
                 patch.object(operator.prior, 'retained_calibration_decision', return_value={'accepted': True}), \
                 patch.object(operator, 'source_revision', return_value=a.cert['source_commit']), \
                 patch.object(operator, 'check_runtime'), patch.object(operator, 'verified_advance'), \
                 patch.object(runtime, 'owned', owned), patch.object(operator.prior.input_refusal, 'run_episode', actor), \
                 patch.object(runtime.time, 'time', return_value=e.plan['controller_start_unix'] + 600):
                with self.assertRaises(TimeoutError):
                    operator.collect(f.manifest, f.assets, f.state, 'final', 2,
                                     a.approval, s.digest(a.approval), e.amendment)
                expected_row = f.spec['stages']['final']['schedule'][12]
                self.assertEqual(calls, [(f.spec['stages']['final']['blocks'][0], expected_row,
                                          operator.prior.capacity.respond, 600)])
                newroot = f.state / 'final/shard-002'
                start = s.collect.read(newroot / 'start.json')
                self.assertEqual(start['package_sha256'], s.digest(f.manifest))
                self.assertEqual(start['execution_amendment_sha256'], s.digest(e.amendment))
                operator.prior.original.verify_seal(newroot)
                self.assertEqual(len(list((f.state / 'registry').glob('*.json'))), 13)
                for attempted in (1, 2):
                    with self.assertRaisesRegex(ValueError, 'order'):
                        operator.collect(f.manifest, f.assets, f.state, 'final', attempted,
                                         a.approval, s.digest(a.approval), e.amendment)
                self.assertEqual(len(calls), 1)

    def test_controls_waive_exact_behavior_pause_and_never_a_technical_pause(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
            a = self.advance_fixture(f, report=self.report(correct=6, incorrect=6))
            with patch.object(operator.package, 'verify', return_value=spec):
                self.amended_advance(f, amendment, a)
                pause = dict(schema='cloud32b-final360-pause-v1', package_sha256=s.digest(f.manifest),
                             assets_sha256=s.digest(f.assets), generation=1, completed_shard=1,
                             prefix_seals=operator.prefix_seals(f.state, 1), created_unix=time.time(),
                             reason='batch_health_requires_technical_review')
                pause_path = f.state / 'decisions/pause-0001.json'; pause_path.write_text(json.dumps(pause))
                with self.assertRaises(FileNotFoundError):
                    operator.check_controls(f.state, f.manifest, f.assets, amendment)
                waiver = operator.pause_waiver(f.state, f.manifest, f.assets, amendment, pause_path)
                waiver_path = f.state / 'decisions/finish-pause-0001-waiver.json'
                waiver_path.write_text(json.dumps(waiver))
                self.assertEqual(operator.check_controls(f.state, f.manifest, f.assets, amendment), 1)
                self.assertFalse((f.state / 'decisions/resume-0001.json').exists())
                pause['reason'] = 'uncertain_or_interrupted_batch_no_retry'
                pause_path.write_text(json.dumps(pause))
                with self.assertRaisesRegex(ValueError, 'technical'):
                    operator.check_controls(f.state, f.manifest, f.assets, amendment)

    def test_preflight_accepts_sealed_used_prefix_and_never_calls_model(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); e = self.extension_fixture(f)
            f.assets.write_text(json.dumps(dict(model_path='/synthetic/model', vocabulary_path='/synthetic/vocab')))
            self.old_prefix_and_admission(f, e)
            packages = b'synthetic dpkg inventory'
            original_read = s.collect.read
            def read(path):
                if str(path).endswith('qualification-v1/runtime.json'):
                    return {'dpkg_inventory_sha256': runtime.frozen.sha256(packages).hexdigest()}
                return original_read(path)
            def vocabulary(cmd, *, input, **_):
                pairs = dict(zip(s.qwen.TAGS, s.qwen.IDS, strict=True))
                if cmd[-1] == 'tokenize': return SimpleNamespace(stdout=(str(pairs[input.decode()])+'\n').encode())
                return SimpleNamespace(stdout={v: k for k, v in pairs.items()}[int(input)].encode())
            with patch.object(operator.package, 'verify', return_value=e.spec), \
                 patch.object(operator.tasks, 'verify', return_value=f.spec), \
                 patch.object(operator, 'ASSETS_SHA256', s.digest(f.assets)), \
                 patch.object(operator, 'check_runtime'), patch.object(operator, 'source_revision', return_value='1'*40), \
                 patch.object(runtime.frozen, 'admit_assets'), patch.object(runtime.frozen.old, 'gpu', return_value='') as gpu, \
                 patch.object(operator.subprocess, 'check_output', return_value=packages), \
                 patch.object(operator.subprocess, 'run', side_effect=vocabulary), \
                 patch.object(s.collect, 'read', side_effect=read), \
                 patch.object(operator.prior.capacity, 'respond', side_effect=AssertionError('no model calls')):
                result = operator.preflight(f.manifest, e.amendment, f.assets, f.state)
                self.assertEqual(result['model_generations'], 0)
                self.assertEqual(result['migration_prefix_seals'], operator.prefix_seals(f.state, 1))
                self.assertEqual(len(result['vocabulary']), len(s.qwen.TAGS))
                gpu.return_value = 'occupied pid'
                with self.assertRaisesRegex(ValueError, 'occupied'):
                    operator.preflight(f.manifest, e.amendment, f.assets, f.state)

    def amended_advance(self, f, amendment, a):
        waiver_path = f.state / 'decisions' / 'advance-final-001-waiver.json'
        waiver = operator.policy_waiver(f.state, a.shard, f.manifest, amendment, a.report,
                                        a.health_path, a.replay_path)
        waiver_path.write_text(json.dumps(waiver))
        decision = dict(a.decision, schema='cloud32b-final360-finish-advance-v1',
                        execution_amendment_sha256=s.digest(amendment),
                        policy_waiver_sha256=s.digest(waiver_path), continuation_review_sha256=None)
        a.decision_path.write_text(json.dumps(decision))
        return SimpleNamespace(**locals())

    def test_existing_advance_is_verified_by_its_original_operator(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
            a = self.advance_fixture(f)
            original_bytes = a.decision_path.read_bytes()
            with patch.object(operator.package, 'verify', return_value=spec), \
                 patch.object(operator.prior, 'verified_advance', wraps=operator.prior.verified_advance) as verify:
                operator.verified_advance(f.state, a.shard, 'final', f.manifest, amendment)
                verify.assert_called_once_with(f.state, a.shard, 'final', f.manifest)
            self.assertEqual(a.decision_path.read_bytes(), original_bytes)

    def test_unreviewed_historical_flag_does_not_silently_become_a_new_waiver(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
            a = self.advance_fixture(f, report=self.report(correct=6, incorrect=6))
            with patch.object(operator.package, 'verify', return_value=spec):
                with self.assertRaises(FileNotFoundError):
                    operator.verified_advance(f.state, a.shard, 'final', f.manifest, amendment)

    def test_amended_quality_flags_advance_with_named_waiver_without_false_review(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
            a = self.advance_fixture(f, report=self.report(correct=3, incorrect=6, ungradable=3))
            with patch.object(operator.package, 'verify', return_value=spec):
                amended = self.amended_advance(f, amendment, a)
                operator.verified_advance(f.state, a.shard, 'final', f.manifest, amendment)
            self.assertFalse(a.review_path.exists())
            self.assertNotIn('reviewed', amended.waiver)
            self.assertEqual(a.health['status'], 'review_required')
            self.assertEqual(a.health['correct'], 3)
            self.assertEqual(a.health['ungradable'], 3)
            self.assertEqual(a.health['final_study_assigned'], 360)

    def test_waiver_cannot_hide_undelivered_results_or_wrong_amendment(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
            a = self.advance_fixture(f)
            with patch.object(operator.package, 'verify', return_value=spec):
                amended = self.amended_advance(f, amendment, a)
                a.report['rows'][0]['verified_result_deliveries'] = 0
                a.replay_path.write_text(json.dumps(a.report))
                amended.decision['replay_report_sha256'] = s.digest(a.replay_path)
                a.decision_path.write_text(json.dumps(amended.decision))
                with self.assertRaisesRegex(ValueError, 'undelivered'):
                    operator.verified_advance(f.state, a.shard, 'final', f.manifest, amendment)
            with patch.object(operator.package, 'verify', return_value=dict(spec, task_package_sha256='e' * 64)):
                with self.assertRaisesRegex(ValueError, 'another scientific'):
                    operator.verified_advance(f.state, a.shard, 'final', f.manifest, amendment)

    def test_fabricated_review_or_changed_prefix_is_not_a_policy_waiver(self):
        for changes in ({'reviewed': True}, {'prefix_seals': {}}, {'behavioral_pause_waived': False}):
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as directory:
                f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
                a = self.advance_fixture(f)
                with patch.object(operator.package, 'verify', return_value=spec):
                    amended = self.amended_advance(f, amendment, a)
                    amended.waiver_path.write_text(json.dumps(dict(amended.waiver, **changes)))
                    amended.decision['policy_waiver_sha256'] = s.digest(amended.waiver_path)
                    a.decision_path.write_text(json.dumps(amended.decision))
                    with self.assertRaisesRegex(ValueError, 'policy waiver'):
                        operator.verified_advance(f.state, a.shard, 'final', f.manifest, amendment)

    def test_replay_preserves_old_report_and_binds_new_execution_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); amendment, spec = self.amendment(f)
            a = self.advance_fixture(f)
            with patch.object(operator.package, 'verify', return_value=spec), \
                 patch.object(operator.prior, 'replay', return_value=dict(a.report)):
                self.assertEqual(operator.replay(f.manifest, a.shard, amendment), a.report)
                start = s.collect.read(a.shard / 'start.json')
                start['execution_amendment_sha256'] = s.digest(amendment)
                (a.shard / 'start.json').write_text(json.dumps(start))
                (a.shard / 'admission.json').write_text(json.dumps(dict(
                    schema='cloud32b-final360-finish-admission-v1', execution_amendment_sha256=s.digest(amendment))))
                (a.shard / 'execution-amendment.json').write_bytes(amendment.read_bytes())
                result = operator.replay(f.manifest, a.shard, amendment)
                self.assertEqual(result['execution_amendment_sha256'], s.digest(amendment))
                self.assertEqual(result['package_sha256'], s.digest(f.manifest))
                (a.shard / 'execution-amendment.json').write_text('{}')
                with self.assertRaisesRegex(ValueError, 'recorded execution amendment'):
                    operator.replay(f.manifest, a.shard, amendment)


if __name__ == '__main__': unittest.main()
