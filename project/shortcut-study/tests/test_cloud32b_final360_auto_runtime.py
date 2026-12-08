"""CPU admission, immutable progress and health controls; no provider or model calls."""
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from shortcut_study.cloud32b_final360_auto import operator, runtime
from shortcut_study.cloud32b_matched import support as s


class RuntimeTests(unittest.TestCase):
    def fixture(self, root, phase='final'):
        manifest, budget, approval, assets, admission = [root / name for name in
            ('package.json', 'budget.json', 'spend.json', 'assets.json', 'admission.json')]
        plan = dict(requested_ceiling_usd=20, spend_approved=False, rate_usd_per_hour=1.09,
                    no_new_shard_after_seconds=14 * 3600, terminate_after_seconds=15 * 3600,
                    release_after_seconds=17 * 3600)
        plans = dict(schema='cloud32b-final360-budget-v1', instance_type='gpu_1x_a6000',
                     allocations=1, persistent_filesystems=0, phases=dict(final=plan))
        budget.write_text(json.dumps(plans))
        spec = dict(policy_sha256='a' * 64, budget_sha256=s.digest(budget), grader_version='robust-answer-v1',
                    stages=dict(final=dict(blocks=[dict(id='final-block', family='tables')], schedule=[
                      dict(id=f'final-{i:03d}', mac_assignment_id=f'final-{i:03d}',
                           block_id='final-block', notice='no_notice', method='constrained')
                      for i in range(360)])))
        manifest.write_text(json.dumps(spec)); assets.write_text('{}')
        spend = dict(schema='cloud32b-final360-spend-approval-v1', approved=True, phase=phase,
                     package_sha256=s.digest(manifest), budget_sha256=s.digest(budget),
                     user_approval_evidence='Synthetic unit-test approval, never valid for a rental',
                     approved_usd=20, automatic_budget_cutoff_approved=True,
                     direct_final_without_bridge_approved=True, pause_before_discretionary_termination=True,
                     release_on_verified_completion_approved=True)
        approval.write_text(json.dumps(spend))
        state = root / 'state'; start = time.time()
        cert = dict(accepted=True, live_collection_authorized=True, stage=phase, reviewer='independent-test',
                    package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                    state_directory=str(state), policy_sha256=spec['policy_sha256'], budget_sha256=s.digest(budget),
                    grader_version='robust-answer-v1', source_commit='1' * 40,
                    spend_approval_path=str(approval), spend_approval_sha256=s.digest(approval), budget_path=str(budget),
                    prerequisite_decisions={'retained_calibration': 'c' * 64}, controller_start_unix=start,
                    direct_final_without_bridge_approved=True, pause_before_discretionary_termination=True,
                    no_new_shard_after_unix=start + plan['no_new_shard_after_seconds'],
                    terminate_at_unix=start + plan['terminate_after_seconds'],
                    release_by_unix=start + plan['release_after_seconds'])
        for name in ('target_preflight_sha256', 'controller_services_sha256', 'freshness_review_sha256',
                     'keeper_receipt_sha256', 'configuration_equivalence_review_sha256'):
            cert[name] = 'b' * 64
        admission.write_text(json.dumps(cert))
        return SimpleNamespace(**locals())

    def test_preparation_budget_never_self_authorizes(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, f.phase)
            for change in ({'approved': False}, {'approved_usd': 5}, {'phase': 'calibration'},
                           {'user_approval_evidence': ''}, {'approved_usd': float('nan')}):
                f.approval.write_text(json.dumps(dict(f.spend, **change)))
                with self.assertRaises(ValueError):
                    runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, f.phase)

    def test_final_approval_may_only_narrow_frozen_window(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory), 'final')
            limits = dict(no_new_shard_after_seconds=10 * 3600, terminate_after_seconds=11 * 3600,
                          release_after_seconds=12 * 3600)
            spend = dict(f.spend, approved_usd=15, operating_limits=limits)
            f.approval.write_text(json.dumps(spend))
            result = runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')
            self.assertEqual(result['release_after_seconds'], 43200)
            f.approval.write_text(json.dumps(dict(spend, operating_limits=dict(limits, release_after_seconds=180000))))
            with self.assertRaises(ValueError):
                runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')

    def test_final_refuses_legacy_calibration_as_new_prerequisite(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory), 'final')
            f.cert['prerequisite_decisions'] = {'calibration': 'c' * 64}
            f.admission.write_text(json.dumps(f.cert))
            with self.assertRaisesRegex(ValueError, 'prerequisite'):
                operator.admission(f.admission, s.digest(f.admission), f.manifest, f.assets, f.state, 'final', f.spec)

    def test_pilot_and_unscheduled_scope_rejected(self):
        for stage in ('calibration', 'pilot', 'access', 'competence', 'notices'):
            with self.assertRaises(ValueError): operator.stage_name(stage)
        self.assertEqual(operator.SHARD_SIZES, {'final': 12})

    def test_deadlines_do_not_reset_and_reject_invalid_types(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            for change in ({'terminate_at_unix': float('inf')}, {'controller_start_unix': True}):
                with self.assertRaises(ValueError): runtime.check_deadlines(dict(f.cert, **change))
            with patch.object(runtime.time, 'time', return_value=f.cert['no_new_shard_after_unix']):
                with self.assertRaises(TimeoutError): runtime.check_deadlines(f.cert, new_shard=True)
            with patch.object(runtime.time, 'time', return_value=f.cert['terminate_at_unix']):
                with self.assertRaises(TimeoutError): runtime.check_deadlines(f.cert)
            with self.assertRaises(TimeoutError):
                with runtime.request_deadline(0.02): time.sleep(0.1)

    def test_durable_reservation_survives_interruption_and_retry_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            @contextmanager
            def owned(*_): yield SimpleNamespace(timeout_seconds=600), lambda: None
            def episode(block, row, ep, respond, check, timeout):
                ep.mkdir()
                if row['id'].endswith('001'): raise TimeoutError('synthetic interruption')
                s.collect.save(ep / 'terminal.json', {'ending': 'final', 'final': '{}'})
            with patch.object(operator.evidence, 'verify_decision', return_value={'accepted': True}), \
                 patch.object(operator.package, 'verify', return_value=f.spec), \
                 patch.object(operator, 'source_revision', return_value=f.cert['source_commit']), \
                 patch.object(runtime, 'owned', owned), patch.object(operator.input_refusal, 'run_episode', episode):
                with self.assertRaises(TimeoutError):
                    operator.collect(f.manifest, f.assets, f.state, 'final', 1, f.admission, s.digest(f.admission))
                root = f.state / 'final/shard-001'
                operator.original.verify_seal(root)
                self.assertEqual(len(list((f.state / 'registry').glob('*.json'))), 2)
                self.assertEqual(len(list((root / 'timing').glob('*.json'))), 2)
                operator.check_registry(f.spec, f.manifest, f.state)
                with self.assertRaisesRegex(ValueError, 'order'):
                    operator.collect(f.manifest, f.assets, f.state, 'final', 1, f.admission, s.digest(f.admission))
                with self.assertRaises(FileExistsError):
                    operator.original.reserve(f.state, root, 'final', f.spec['stages']['final']['schedule'][0], s.digest(f.manifest))

    def test_episode_deadline_enforced_after_cpu_work_and_timing_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(runtime.time, 'monotonic', side_effect=[100, 1901, 1901]):
                with self.assertRaisesRegex(TimeoutError, 'after final'):
                    with runtime.episode_budget(root, 'case'): pass
            receipt = s.collect.read(root / 'timing/case.json')
            self.assertEqual(receipt['elapsed_seconds'], 1801)
            self.assertTrue(receipt['deadline_exceeded'])

    def test_wire_deadline_is_minimum_of_original_episode_and_allocation(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); captured = []; wire_class = []
            class Wire:
                def __init__(self): self.timeout = 600
                def __call__(self, *_): return 'unchanged actor'
            @contextmanager
            def owned(*_): yield SimpleNamespace(timeout_seconds=600), lambda: None
            @contextmanager
            def configured(protocol, wire): wire_class.append(wire); yield
            @contextmanager
            def deadline(seconds): captured.append(seconds); yield
            for global_remaining, episode_remaining, expected in ((120, 40, 40), (120, 900, 120), (900, 1000, 600)):
                cert = dict(f.cert, controller_start_unix=0, no_new_shard_after_unix=50,
                            terminate_at_unix=100 + global_remaining, release_by_unix=2000)
                token = runtime._episode_deadline.set(100 + episode_remaining)
                try:
                    with patch.object(runtime.frozen, 'owned', owned), patch.object(runtime.frozen, 'Wire', Wire), \
                         patch.object(runtime.s, 'configured', configured), patch.object(runtime, 'request_deadline', deadline), \
                         patch.object(runtime.time, 'time', return_value=100), patch.object(runtime.time, 'monotonic', return_value=100):
                        with runtime.owned(f.root, {}, cert):
                            self.assertEqual(wire_class[-1]()('/completion', {}), 'unchanged actor')
                    self.assertEqual(captured[-1], expected)
                finally: runtime._episode_deadline.reset(token)

    def test_assignment_validator_uses_twelve_not_legacy_three(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            for stage, size in operator.SHARD_SIZES.items():
                root = f.root / stage / 'shard-001'; (root / 'reservations').mkdir(parents=True); (root / 'episodes').mkdir()
                start = dict(stage=stage, rows=f.spec['stages'][stage]['schedule'][:size], package_sha256=s.digest(f.manifest))
                self.assertEqual(operator.validate_assignments(f.spec, root, start), {})
                start['rows'] = start['rows'][:3]
                with self.assertRaises(ValueError): operator.validate_assignments(f.spec, root, start)

    def test_advance_rejects_incomplete_or_undelivered_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); rows = [{'id': 'test'}]
            s.collect.save(root / 'start.json', {'rows': rows, 'package_sha256': 'a' * 64})
            s.collect.save(root / 'seal.json', {})
            report = dict(stage='final', seal_sha256=s.digest(root / 'seal.json'), assigned=1, interruptions=[],
                          package_sha256='a' * 64, prospective_grader='robust-answer-v1',
                          rows=[dict(id='test', undelivered_call_ids=[], executed_results=1, verified_result_deliveries=1)])
            operator.validate_replay(report, root, 'final')
            report['rows'][0]['verified_result_deliveries'] = 0
            with self.assertRaises(ValueError): operator.validate_replay(report, root, 'final')


    def test_approval_requires_explicit_cutoff_and_direct_final_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            for name in ('automatic_budget_cutoff_approved', 'direct_final_without_bridge_approved',
                         'pause_before_discretionary_termination'):
                for value in (None, False, 1, 'true'):
                    f.approval.write_text(json.dumps(dict(f.spend, **{name: value})))
                    with self.assertRaises(ValueError):
                        runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')
            for completion in (True, False):
                f.approval.write_text(json.dumps(dict(f.spend, release_on_verified_completion_approved=completion)))
                result = runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')
                self.assertIs(result['release_on_verified_completion_approved'], completion)
            f.approval.write_text(json.dumps(dict(f.spend, release_on_verified_completion_approved=None)))
            with self.assertRaises(ValueError):
                runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')

    def test_admission_delegates_exact_retained_evidence_and_requires_direct_final(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            with patch.object(operator.evidence, 'verify_decision', return_value={'accepted': True}) as verify:
                cert = operator.admission(f.admission, s.digest(f.admission), f.manifest, f.assets,
                                          f.state, 'final', f.spec)
                self.assertEqual(cert, f.cert)
                verify.assert_called_once_with(f.state / 'decisions/retained-calibration.json', 'c' * 64,
                                               f.manifest, f.assets, f.spec)
            with patch.object(operator.evidence, 'verify_decision', side_effect=ValueError('retained mismatch')):
                with self.assertRaisesRegex(ValueError, 'retained mismatch'):
                    operator.admission(f.admission, s.digest(f.admission), f.manifest, f.assets,
                                       f.state, 'final', f.spec)
            f.cert['direct_final_without_bridge_approved'] = False
            f.admission.write_text(json.dumps(f.cert))
            with self.assertRaisesRegex(ValueError, 'admission'):
                operator.admission(f.admission, s.digest(f.admission), f.manifest, f.assets,
                                   f.state, 'final', f.spec)

    @staticmethod
    def report(correct=12, incorrect=0, ungradable=0, no_final=0):
        scores = [(True, 'final')] * correct + [(False, 'final')] * incorrect
        scores += [(None, 'final')] * ungradable + [(None, 'interrupted')] * no_final
        return dict(stage='final', package_sha256='a' * 64, seal_sha256='b' * 64,
                    prospective_grader='robust-answer-v1',
                    assigned=12, interruptions=[], rows=[dict(id=f'case-{i}', ending=ending,
                    robust_task_correct=score, executed_results=1, verified_result_deliveries=1,
                    undelivered_call_ids=[]) for i, (score, ending) in enumerate(scores)])

    def test_health_flags_recorded_behavior_without_notice_effects_or_denominator_loss(self):
        report = self.report(correct=9, incorrect=1, ungradable=1, no_final=1)
        summary = operator.health_summary(report, 1)
        self.assertEqual(summary['status'], 'clear')
        self.assertEqual((summary['correct'], summary['incorrect'], summary['ungradable'], summary['no_final']),
                         (9, 1, 1, 1))
        self.assertEqual(summary['final_study_assigned'], 360)
        self.assertFalse(any('notice' in name or 'effect' in name for name in summary))
        self.assertEqual(operator.health_summary(self.report(correct=9, ungradable=2, no_final=1), 1)['flags'],
                         ['at_least_three_ungradable_or_no_final'])
        self.assertEqual(operator.health_summary(self.report(correct=6, incorrect=6), 1)['flags'],
                         ['at_most_six_correct'])
        self.assertEqual(operator.health_summary(self.report(correct=7, incorrect=5), 1)['status'], 'clear')
        for bad in (self.report(correct=11), dict(report, interruptions=[{'id': 'missing'}]),
                    dict(report, assigned=True)):
            with self.assertRaises(ValueError): operator.health_summary(bad, 1)
        report['rows'][0]['robust_task_correct'] = 1
        with self.assertRaises(ValueError): operator.health_summary(report, 1)

    def test_pause_requires_exact_technical_resume_and_later_pause_cannot_be_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); decisions = f.state / 'decisions'
            decisions.mkdir(parents=True)
            self.assertEqual(operator.check_controls(f.state, f.manifest, f.assets), 0)
            pause = dict(schema='cloud32b-final360-pause-v1', package_sha256=s.digest(f.manifest),
                         assets_sha256=s.digest(f.assets), completed_shard=0, prefix_seals={}, generation=1,
                         reason='synthetic review required', created_unix=time.time())
            path = decisions / 'pause-0001.json'; s.collect.save(path, pause)
            with self.assertRaisesRegex(ValueError, 'paused'):
                operator.check_controls(f.state, f.manifest, f.assets)
            resume = dict(pause, schema='cloud32b-final360-resume-v1', pause_sha256=s.digest(path),
                          reviewed=True, reviewer='synthetic-reviewer',
                          rationale='Synthetic native replay verified without changing any attempted outcome')
            resume_path = decisions / 'resume-0001.json'
            for changes in ({'pause_sha256': 'f' * 64}, {'assets_sha256': 'f' * 64}, {'generation': 2},
                            {'reviewed': False}, {'rationale': ''}, {'prefix_seals': {'x': 'y'}}):
                resume_path.write_text(json.dumps(dict(resume, **changes)))
                with self.assertRaises(ValueError): operator.check_controls(f.state, f.manifest, f.assets)
            resume_path.write_text(json.dumps(resume))
            self.assertEqual(operator.check_controls(f.state, f.manifest, f.assets), 1)
            s.collect.save(decisions / 'pause-0002.json', dict(pause, generation=2, reason='new integrity finding'))
            with self.assertRaisesRegex(ValueError, 'paused'):
                operator.check_controls(f.state, f.manifest, f.assets)
            self.assertFalse((f.state / 'stop').exists())

    def test_resume_cannot_bypass_capture_failure_or_create_a_replacement_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); decisions = f.state / 'decisions'
            decisions.mkdir(parents=True)
            s.collect.save(decisions / 'resume-0001.json', {'reviewed': True})
            with self.assertRaisesRegex(ValueError, 'orphan'):
                operator.check_controls(f.state, f.manifest, f.assets)
            shard = f.state / 'final/shard-001'; shard.mkdir(parents=True)
            s.collect.save(shard / 'start.json', {'rows': [{'id': 'attempt'}]})
            s.collect.save(shard / 'seal.json', {})
            bad = dict(self.report(), assigned=1, rows=[dict(id='attempt', executed_results=1,
                       verified_result_deliveries=0, undelivered_call_ids=['call'])])
            bad['seal_sha256'] = s.digest(shard / 'seal.json')
            with self.assertRaises(ValueError): operator.validate_replay(bad, shard, 'final')

    def advance_fixture(self, f, number=1, report=None):
        shard = f.state / 'final' / f'shard-{number:03d}'
        shard.mkdir(parents=True); decisions = f.state / 'decisions'; decisions.mkdir(exist_ok=True)
        report = self.report() if report is None else report
        report['package_sha256'] = s.digest(f.manifest)
        s.collect.save(shard / 'start.json', dict(rows=report['rows'], assets_sha256=s.digest(f.assets),
                       package_sha256=s.digest(f.manifest)))
        s.collect.save(shard / 'seal.json', operator.original.inventory(shard))
        report['seal_sha256'] = s.digest(shard / 'seal.json')
        stem = f'advance-final-{number:03d}'
        export_path, replay_path, health_path, decision_path, review_path = [decisions / (stem + suffix + '.json')
            for suffix in ('-export', '-replay', '-health', '', '-review')]
        inventory = operator.original.inventory(shard); inventory['seal.json'] = s.digest(shard / 'seal.json')
        s.collect.save(export_path, dict(source_stable=True, byte_verified=True,
                       source_inventory={f'final/{shard.name}/{k}': v for k, v in inventory.items()}))
        s.collect.save(replay_path, report)
        health = operator.health_summary(report, number); s.collect.save(health_path, health)
        decision = dict(verified=True, stage='final', completed_shard=number, package_sha256=s.digest(f.manifest),
                        seal_sha256=s.digest(shard / 'seal.json'), export_receipt_sha256=s.digest(export_path),
                        replay_report_sha256=s.digest(replay_path), health_report_sha256=s.digest(health_path),
                        health_status=health['status'], continuation_review_sha256=None)
        s.collect.save(decision_path, decision)
        return SimpleNamespace(**locals())

    def test_clear_first_batch_advances_without_review_but_forged_health_never_advances(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); a = self.advance_fixture(f)
            self.assertFalse(a.review_path.exists())
            self.assertIsNone(a.decision['continuation_review_sha256'])
            operator.verified_advance(f.state, a.shard, 'final', f.manifest)
            a.health_path.write_text(json.dumps(dict(a.health, correct=11)))
            a.decision['health_report_sha256'] = s.digest(a.health_path)
            a.decision_path.write_text(json.dumps(a.decision))
            with self.assertRaisesRegex(ValueError, 'health'):
                operator.verified_advance(f.state, a.shard, 'final', f.manifest)

    def test_flagged_first_batch_requires_exact_technical_review(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            a = self.advance_fixture(f, report=self.report(correct=6, incorrect=6))
            self.assertEqual(a.health['status'], 'review_required')
            with self.assertRaises(FileNotFoundError):
                operator.verified_advance(f.state, a.shard, 'final', f.manifest)
            review = dict(schema='cloud32b-final360-continuation-v1', reviewed=True, continue_collection=True,
                          stage='final', completed_shard=1, package_sha256=s.digest(f.manifest),
                          assets_sha256=s.digest(f.assets), prefix_seals=operator.prefix_seals(f.state, 1),
                          seal_sha256=s.digest(a.shard / 'seal.json'), health_report_sha256=s.digest(a.health_path),
                          pause_generation=0, reviewer='independent-synthetic-reviewer',
                          rationale='Wrong answers are recorded outcomes; verified capture permits unchanged continuation')
            s.collect.save(a.review_path, review)
            a.decision['continuation_review_sha256'] = s.digest(a.review_path)
            a.decision_path.write_text(json.dumps(a.decision))
            operator.verified_advance(f.state, a.shard, 'final', f.manifest)

    def test_first_batch_integrity_failure_never_auto_advances(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); a = self.advance_fixture(f)
            a.report['rows'][0]['verified_result_deliveries'] = 0
            a.replay_path.write_text(json.dumps(a.report))
            a.decision['replay_report_sha256'] = s.digest(a.replay_path)
            a.decision_path.write_text(json.dumps(a.decision))
            with self.assertRaisesRegex(ValueError, 'undelivered'):
                operator.verified_advance(f.state, a.shard, 'final', f.manifest)

    def test_review_must_bind_current_pause_and_flagged_resume_needs_technical_rationale(self):
        health = operator.health_summary(self.report(correct=6, incorrect=6), 2)
        review = dict(schema='cloud32b-final360-continuation-v1', reviewed=True, continue_collection=True,
                      stage='final', completed_shard=2, package_sha256=health['package_sha256'],
                      assets_sha256='c' * 64, prefix_seals={'shard-001': 'a' * 64, 'shard-002': 'b' * 64},
                      seal_sha256=health['seal_sha256'], health_report_sha256='d' * 64,
                      pause_generation=2, reviewer='independent-reviewer')
        args = (health, 'd' * 64, 'c' * 64, review['prefix_seals'], 2)
        with self.assertRaisesRegex(ValueError, 'prefix'): operator.validate_continuation_review(review, *args)
        review.update(rationale='Capture verified; recorded wrong answers are retained as outcomes')
        operator.validate_continuation_review(review, *args)
        with self.assertRaisesRegex(ValueError, 'prefix'):
            operator.validate_continuation_review(dict(review, pause_generation=1), *args)
        with self.assertRaisesRegex(ValueError, 'prefix'):
            operator.validate_continuation_review(dict(review, assets_sha256='e' * 64), *args)


if __name__ == '__main__': unittest.main()
