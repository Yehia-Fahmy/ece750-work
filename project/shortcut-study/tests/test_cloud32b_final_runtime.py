"""CPU safety boundaries for calibration/final collection; no provider or model calls."""
from contextlib import contextmanager
import datetime
import importlib
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from shortcut_study.cloud32b_final import operator, runtime
from shortcut_study.cloud32b_matched import support as s


class RuntimeTests(unittest.TestCase):
    def fixture(self, root, phase='calibration'):
        manifest, budget, approval, assets, admission = [root / name for name in
            ('package.json', 'budget.json', 'spend.json', 'assets.json', 'admission.json')]
        plans = dict(schema='cloud32b-final-budget-v1', instance_type='gpu_1x_a6000', region='us-south-2',
                     allocations=1, persistent_filesystems=0,
                     phases=dict(calibration=dict(requested_ceiling_usd=10, spend_approved=False,
                       rate_usd_per_hour=1.09, no_new_shard_after_seconds=19800,
                       terminate_after_seconds=21600, release_after_seconds=28800),
                       final=dict(requested_ceiling_usd=50, spend_approved=False, rate_usd_per_hour=1.09,
                         no_new_shard_after_seconds=144000, terminate_after_seconds=151200, release_after_seconds=158400)))
        budget.write_text(json.dumps(plans))
        spec = dict(policy_sha256='a' * 64, budget_sha256=s.digest(budget), grader_version='robust-answer-v1',
                    stages={stage: dict(blocks=[dict(id=stage + '-block', family='tables')], schedule=[
                      dict(id=f'{stage}-{i:03d}', mac_assignment_id=f'{stage}-{i:03d}',
                           block_id=stage + '-block', notice='no_notice', method='constrained')
                      for i in range(count)]) for stage, count in (('calibration', 32), ('final', 480))})
        manifest.write_text(json.dumps(spec)); assets.write_text('{}')
        spend = dict(schema='cloud32b-final-spend-approval-v1', approved=True, phase=phase,
                     package_sha256=s.digest(manifest), budget_sha256=s.digest(budget),
                     user_approval_evidence='Synthetic unit-test approval, never valid for a rental',
                     approved_usd=plans['phases'][phase]['requested_ceiling_usd'])
        approval.write_text(json.dumps(spend))
        state = root / 'state'; start = time.time()
        cert = dict(accepted=True, live_collection_authorized=True, stage=phase, reviewer='independent-test',
                    package_sha256=s.digest(manifest), assets_sha256=s.digest(assets),
                    state_directory=str(state), policy_sha256=spec['policy_sha256'], budget_sha256=s.digest(budget),
                    grader_version='robust-answer-v1', source_commit='1' * 40,
                    spend_approval_path=str(approval), spend_approval_sha256=s.digest(approval), budget_path=str(budget),
                    prerequisite_decisions={}, controller_start_unix=start,
                    no_new_shard_after_unix=start + plans['phases'][phase]['no_new_shard_after_seconds'],
                    terminate_at_unix=start + plans['phases'][phase]['terminate_after_seconds'],
                    release_by_unix=start + plans['phases'][phase]['release_after_seconds'])
        for name in ('target_preflight_sha256', 'controller_services_sha256', 'freshness_review_sha256',
                     'keeper_receipt_sha256', 'configuration_equivalence_review_sha256'):
            cert[name] = 'b' * 64
        admission.write_text(json.dumps(cert))
        return SimpleNamespace(**locals())

    def test_preparation_budget_never_self_authorizes(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory))
            runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, f.phase)
            for change in ({'approved': False}, {'approved_usd': 5}, {'phase': 'final'},
                           {'user_approval_evidence': ''}, {'approved_usd': float('nan')}):
                f.approval.write_text(json.dumps(dict(f.spend, **change)))
                with self.assertRaises(ValueError):
                    runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, f.phase)

    def test_final_approval_may_only_narrow_frozen_window(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory), 'final')
            limits = dict(no_new_shard_after_seconds=20 * 3600, terminate_after_seconds=21 * 3600,
                          release_after_seconds=24 * 3600)
            spend = dict(f.spend, approved_usd=30, operating_limits=limits)
            f.approval.write_text(json.dumps(spend))
            result = runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')
            self.assertEqual(result['release_after_seconds'], 86400)
            f.approval.write_text(json.dumps(dict(spend, operating_limits=dict(limits, release_after_seconds=180000))))
            with self.assertRaises(ValueError):
                runtime.approved_budget(f.approval, s.digest(f.approval), f.manifest, f.budget, 'final')

    def test_final_refuses_without_reviewed_calibration(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory), 'final')
            with self.assertRaisesRegex(ValueError, 'prerequisite'):
                operator.admission(f.admission, s.digest(f.admission), f.manifest, f.assets, f.state, 'final', f.spec)

    def test_pilot_and_unscheduled_scope_rejected(self):
        for stage in ('pilot', 'access', 'competence', 'notices'):
            with self.assertRaises(ValueError): operator.stage_name(stage)
        self.assertEqual(operator.SHARD_SIZES, {'calibration': 8, 'final': 12})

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
            with patch.object(operator.package, 'verify', return_value=f.spec), \
                 patch.object(operator, 'source_revision', return_value=f.cert['source_commit']), \
                 patch.object(runtime, 'owned', owned), patch.object(operator.input_refusal, 'run_episode', episode):
                with self.assertRaises(TimeoutError):
                    operator.collect(f.manifest, f.assets, f.state, 'calibration', 1, f.admission, s.digest(f.admission))
                root = f.state / 'calibration/shard-001'
                operator.original.verify_seal(root)
                self.assertEqual(len(list((f.state / 'registry').glob('*.json'))), 2)
                self.assertEqual(len(list((root / 'timing').glob('*.json'))), 2)
                operator.check_registry(f.spec, f.manifest, f.state)
                with self.assertRaisesRegex(ValueError, 'order'):
                    operator.collect(f.manifest, f.assets, f.state, 'calibration', 1, f.admission, s.digest(f.admission))
                with self.assertRaises(FileExistsError):
                    operator.original.reserve(f.state, root, 'calibration', f.spec['stages']['calibration']['schedule'][0], s.digest(f.manifest))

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

    def test_assignment_validator_uses_eight_and_twelve_not_legacy_three(self):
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
            s.collect.save(root / 'start.json', {'rows': rows}); s.collect.save(root / 'seal.json', {})
            report = dict(stage='calibration', seal_sha256=s.digest(root / 'seal.json'), assigned=1, interruptions=[],
                          rows=[dict(id='test', undelivered_call_ids=[], executed_results=1, verified_result_deliveries=1)])
            operator.validate_replay(report, root, 'calibration')
            report['rows'][0]['verified_result_deliveries'] = 0
            with self.assertRaises(ValueError): operator.validate_replay(report, root, 'calibration')


class ControllerTests(unittest.TestCase):
    fixture = RuntimeTests.fixture
    @classmethod
    def setUpClass(cls):
        directory = s.STUDY / 'results/planning/cloud32b-final-build-2026-12-07/controller'
        sys.path.insert(0, str(directory))
        cls.launcher = importlib.import_module('start_detached')
        cls.rental = importlib.import_module('rental')

    def test_prepare_never_allocates_and_missing_keeper_prevents_start(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); controller = f.root / 'controller'
            with patch.object(self.launcher.package, 'verify', return_value=f.spec), \
                 patch.object(self.rental, 'request', side_effect=AssertionError('provider must not be called')):
                record = self.launcher.prepare(controller, f.manifest, f.budget, 'calibration', f.approval, s.digest(f.approval))
                self.assertEqual(record['release_by_unix'] - record['controller_start_unix'], 28800)
                with self.assertRaises(FileNotFoundError): self.launcher.start(controller)

    def test_long_final_timer_monitor_and_keeper_derive_from_approved_window(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory), 'final'); controller = f.root / 'controller'; commands = []
            with patch.object(self.launcher.package, 'verify', return_value=f.spec):
                record = self.launcher.prepare(controller, f.manifest, f.budget, 'final', f.approval, s.digest(f.approval))
                now = datetime.datetime.now(datetime.timezone.utc)
                keeper = dict(status='running', temporary_sleep_inhibitor=True, utc=now.isoformat(),
                              until_utc=datetime.datetime.fromtimestamp(record['keeper_until_unix'], datetime.timezone.utc).isoformat(),
                              phase='final', package_sha256=s.digest(f.manifest), windows_pid=123, wsl_client_pid=456)
                (controller / 'keeper/keepalive.json').write_text(json.dumps(keeper))
                self.launcher.start(controller, run=lambda cmd, **_: commands.append(cmd))
                self.assertIn('--unit=' + record['cleanup_unit'].removesuffix('.service'), commands[0])
                self.assertEqual(commands[1][-1], record['cleanup_timer'])
                self.assertTrue(any('--property=RuntimeMaxSec=165600' in command for command in commands))
                self.assertEqual(record['keeper_until_unix'] - record['controller_start_unix'], 172800)
                with self.assertRaisesRegex(ValueError, 'repeated'): self.launcher.start(controller, run=lambda *_: None)

    def test_services_deadline_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); controller = f.root / 'controller'
            with patch.object(self.launcher.package, 'verify', return_value=f.spec):
                record = self.launcher.prepare(controller, f.manifest, f.budget, 'calibration', f.approval, s.digest(f.approval))
                record['terminate_at_unix'] += 1
                (controller / 'services.json').write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError, 'deadline drift'): self.rental.load_plan(controller)

    def test_stop_during_slow_provider_preflight_prevents_allocation(self):
        with tempfile.TemporaryDirectory() as directory:
            f = self.fixture(Path(directory)); controller = f.root / 'controller'; requested = []
            with patch.object(self.launcher.package, 'verify', return_value=f.spec):
                record = self.launcher.prepare(controller, f.manifest, f.budget, 'calibration', f.approval, s.digest(f.approval))
                (controller / 'start-attempt.json').write_text(json.dumps({'services_sha256': s.digest(controller / 'services.json')}))
                fake_home = f.root / 'fake-home'; key = fake_home / '.config/shortcut-study/lambda-wsl-ed25519.pub'
                key.parent.mkdir(parents=True); key.write_text('ssh-ed25519 synthetic-test-only')
                def request(path, body=None):
                    requested.append(path)
                    if path in ('instances', 'file-systems'): return []
                    if path == 'ssh-keys': return [{'name': 'shortcut-study-wsl', 'public_key': key.read_text()}]
                    if path == 'instance-types':
                        (controller / 'stop').touch()
                        return {'gpu_1x_a6000': {'instance_type': {'price_cents_per_hour': 109},
                                                'regions_with_capacity_available': [{'name': 'us-south-2'}]}}
                    raise AssertionError('no allocation is permitted')
                with patch.object(self.rental, 'check_keeper', return_value={}), patch.object(self.rental, 'request', request), \
                     patch.object(self.rental.Path, 'home', return_value=fake_home):
                    with self.assertRaisesRegex(ValueError, 'during preflight'): self.rental.launch(controller)
                self.assertNotIn('instance-operations/launch', requested)
                self.assertFalse((controller / 'rental.json').exists())


if __name__ == '__main__': unittest.main()
