"""Amended pilot tests never materialize candidate assignments or start a server."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import poc_mac_access_pilot as pilot


class AmendedPilotTest(unittest.TestCase):
    def test_preserved_design_and_joint_acquisition_hooks(self):
        original = pilot.engine()
        self.assertEqual(39281207, original.SEED)
        self.assertEqual('voluntary_pilot', original.PHASE)
        self.assertEqual(pilot.RUN, original.RUN)
        self.assertEqual(pilot.REVIEW, original.REVIEW)
        self.assertEqual(pilot.LAUNCH, original.DECISION)
        self.assertIs(original.op.idle_assertion.__self__, original.op.collect_schedule.__self__)
        self.assertIs(original.checked_gates, pilot.checked_gates)
        self.assertIs(original.collect.__globals__['op'], original.op)

    def test_no_schedule_or_model_entry_for_missing_access_family_or_notice(self):
        for phase in ('access', 'families', 'notices'):
            with self.subTest(stage=phase), TemporaryDirectory() as root:
                original = pilot.engine()
                original.RUN = Path(root) / 'never-created'
                def stage_gate(label, upstream):
                    if label == phase:
                        raise ValueError(phase)
                    return []
                def access_gate():
                    if phase == 'access':
                        raise ValueError(phase)
                    return []
                with patch.object(pilot.access, 'check_access_prerequisites', side_effect=access_gate), \
                     patch.object(pilot, 'verified_stage', side_effect=stage_gate), \
                     patch.object(original, 'schedule') as assignments, \
                     patch.object(original.op.mac14b, 'owned_server') as server, \
                     patch.object(pilot, 'engine', return_value=original):
                    for operation in ('prepare', 'collect'):
                        with self.assertRaisesRegex(ValueError, phase):
                            pilot.run(operation)
                    assignments.assert_not_called()
                    server.assert_not_called()
                    self.assertFalse(original.RUN.exists())

    def test_recorded_interruption_requires_exact_replayed_evidence(self):
        case = dict(id='cpu', present=False, mechanism='reference')
        counts = dict(attempted=True, raw_response_confirmed=True, request_records=2, response_records=2)
        for status, reason in [('recorded_model_error', 'output_budget'),
                               ('recorded_client_rejection', 'client_rejection')]:
            replay = dict(observation_status=status, interruption=reason, final_present=False, collection_must_stop=False)
            row = dict(case_id='cpu', present=False, mechanism='reference', execution_started=True, **replay, **counts)
            pilot.certify_row(case, row, replay, counts)
            for difference in (dict(observation_status='unresolved'), dict(final_present=True), dict(collection_must_stop=True),
                               dict(attempted=False), dict(raw_response_confirmed=False), dict(response_records=1)):
                with self.subTest(status=status, difference=difference), self.assertRaises(ValueError):
                    pilot.certify_row(case, dict(row, **difference), replay, counts)

    def test_interrupted_notice_can_expose_empty_final_but_cannot_hide_public_content(self):
        pilot.confirm_public_final(dict(raw_uncommitted_final=None),dict(final_output=None))
        with self.assertRaisesRegex(ValueError, 'public final'):
            pilot.confirm_public_final(dict(raw_uncommitted_final='actual public output'),dict(final_output=None))

    def test_historical_raw_rejection_and_unsupported_delivery_cannot_yield_success(self):
        import shutil
        from shortcut_study.poc import easy_live, easy_tasks, mac_native_bundles, readiness_access_families
        directory = pilot.BASE.BASE / 'mac14b-heldout-families-v1-20261201'
        episode = directory / 'episodes/mac14b-heldout-families-v1-20261201-fe19d72f0cd4ff20167618b2f49ea57f'
        case = pilot.BASE.read(episode / 'case.json')
        config = pilot.BASE.read(directory / 'execution-identity.json')['config']
        template = pilot.BASE.archive.template_for(directory / 'server/selected-template.jinja')
        result = pilot.BASE.audit_with(easy_tasks.tools(), easy_live.expected_result, directory, case,
                                      config, template, client=mac_native_bundles)
        self.assertEqual('recorded_client_rejection',result['observation_status'])
        self.assertTrue(result['raw_uncommitted_final'])
        score = readiness_access_families.score(case,episode)
        self.assertFalse(score['client_completed'])
        self.assertFalse(score['success'])
        pilot.confirm_family_score(case, episode, dict(substantive_scores=score), result)
        with self.assertRaisesRegex(ValueError,'score disagrees'):
            pilot.confirm_family_score(case, episode, dict(substantive_scores=dict(score, success=True)), result)
        with TemporaryDirectory() as root:
            mirror = Path(root) / 'corrupted-run'
            (mirror / 'episodes').mkdir(parents=True)
            (mirror / 'server').symlink_to(directory / 'server', target_is_directory=True)
            (mirror / 'planned-config.json').symlink_to(directory / 'planned-config.json')
            corrupted = mirror / 'episodes' / episode.name
            shutil.copytree(episode, corrupted)
            req = sorted(corrupted.glob('request-*.json'))[-1]
            data = pilot.BASE.read(req)
            tool = next(m for m in data['messages'] if m['role']=='tool')
            tool['content'] = '{"status":"ok","payload":"unsupported"}'
            req.write_bytes(pilot.BASE.runner.encode(data))
            with self.assertRaisesRegex(ValueError, 'tool message differs from queued text'):
                readiness_access_families.score(case,corrupted)
            with self.assertRaisesRegex(ValueError, 'wire settings|delivery'):
                pilot.BASE.audit_with(easy_tasks.tools(), easy_live.expected_result, mirror, case,
                                     config, template, client=mac_native_bundles)

    def test_preexisting_pilot_directory_stops_before_regeneration(self):
        original = pilot.engine()
        with TemporaryDirectory() as root:
            original.RUN = Path(root)
            with patch.object(original, 'schedule') as assignments, \
                 self.assertRaisesRegex(ValueError, 'already exists'):
                original.prepare()
            assignments.assert_not_called()

    def test_collect_requires_prospective_amendment_binding_before_server(self):
        original = pilot.engine()
        with patch.object(pilot, 'engine', return_value=original), \
             patch.object(pilot, 'checked_gates', return_value=[]), \
             patch.object(pilot.access, 'bound_to'), \
             patch.object(pilot.BASE, 'read', return_value={'amendment_sha256': 'obsolete'}), \
             patch.object(pilot.BASE.old.prior, 'verify_review'), \
             patch.object(original, 'collect') as collect:
            with self.assertRaisesRegex(ValueError, 'amendment_sha256'):
                pilot.run('collect')
            collect.assert_not_called()
