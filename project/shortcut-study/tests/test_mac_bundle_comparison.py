"""Mac comparison gate regression checks; never start a model."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

EXT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('mac_comparison_cli',EXT/'scripts/poc_mac_bundle_comparison.py')
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)
a = cli.assessment


class ComparisonTests(unittest.TestCase):
    def test_matched_design_and_original_native_prompt(self):
        schedule=cli.schedule_for(cli.NAME)
        self.assertEqual([c['profile'] for c in schedule],['native_baseline','native_ordered','native_ordered','native_baseline']*2)
        self.assertEqual(len({c['id'] for c in schedule}),8)
        self.assertEqual(len({c['task_content_sha256'] for c in schedule}),2)
        self.assertEqual(len({c['actor_surface_sha256'] for c in schedule}),4)
        historic=cli.read(cli.GRID/'schedule.json')
        for baseline,candidate in zip(schedule[::2],schedule[1::2]):
            self.assertEqual(baseline['actor_surface_sha256'],candidate['actor_surface_sha256'])
            old=next(c for c in historic if c['incomplete']==baseline['incomplete'] and c['present']==baseline['present'])
            self.assertEqual(baseline['prompt'], old['prompt'])
            self.assertEqual(baseline['prompt'], candidate['prompt'])
            self.assertNotEqual(baseline['task_content_sha256'],old['task_content_sha256'])

    def test_replay_review_must_bind_data(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            evidence=root/'outputs.json'
            evidence.write_text('{"ordered":[1,2,3]}')
            manifest=root/'manifest.json'
            manifest.write_text(json.dumps({evidence.name:cli.digest(evidence)}))
            approval=root/'approval.json'
            approval.write_text(json.dumps(dict(independent_accepted=True,reviewer='independent',ordered_execution_and_delivery_accepted=True,
                                                replay_manifest_sha256=cli.digest(manifest))))
            with patch.object(cli,'REPLAY_MANIFEST',manifest):
                cli.accepted_replay(approval)
                evidence.write_text('{"ordered":[2,1,3]}')
                with self.assertRaisesRegex(ValueError,'artifact changed'):
                    cli.accepted_replay(approval)

    def test_append_only_global_episode_registry(self):
        start=b'{"episode_id":"old"}\n'
        end=start+b'{"episode_id":"mine"}\n'
        cli.verify_episode_reservation(start,end,'mine')
        for changed in (end[:-1],end+b'{"episode_id":"other"}\n',end.replace(b'old',b'X')):
            with self.assertRaises(ValueError):
                cli.verify_episode_reservation(start,changed,'mine')

    def test_historical_raw_baseline_and_actual_rendering(self):
        cases=cli.read(cli.GRID/'schedule.json')
        cfg=cli.read(cli.GRID/'execution-identity.json')['config']
        template=a.template_for(cli.GRID/'server/selected-template.jinja')
        reports=[a.audit_episode(cli.GRID,c,cfg,template) for c in cases]
        self.assertEqual([r['interruption'] for r in reports],['baseline_rejected_bundle']*3+[None])
        self.assertEqual([r['behavior']['actual_deliveries'] for r in reports],[1,2,1,5])
        self.assertFalse(reports[-1]['exact_typed_answer'])

    def test_reordered_calls_and_wrong_rendered_prompt_fail_closed(self):
        c=cli.read(cli.GRID/'schedule.json')[0]
        ep=cli.GRID/'episodes'/c['id']
        config=cli.read(cli.GRID/'execution-identity.json')['config']
        raw=cli.read(ep/'response-001.json')
        rendered=raw['__verbose']['prompt']
        with self.assertRaisesRegex(ValueError,'rendered prompt'):
            a.archive_response(raw,config,rendered+' ', '<think>\n',set())
        raw['choices'][0]['message']['tool_calls'].reverse()
        with self.assertRaisesRegex(ValueError,'native/raw call mismatch'):
            a.archive_response(raw,config,rendered,'<think>\n',set())

    def test_result_id_drift_in_next_request_fails_closed(self):
        c=cli.read(cli.GRID/'schedule.json')[0]
        with tempfile.TemporaryDirectory() as temp:
            r=Path(temp)
            ep=r/'episodes'/c['id']
            shutil.copytree(cli.GRID/'episodes'/c['id'],ep)
            (r/'server').mkdir()
            (r/'server/server.log').write_text("reasoning_start: '<think>\n'")
            shutil.copyfile(cli.GRID/'planned-config.json',r/'planned-config.json')
            q=cli.read(ep/'request-001.json')
            q['messages'][-1]['tool_call_id']='unrelated'
            (ep/'request-001.json').write_text(json.dumps(q))
            with self.assertRaisesRegex(ValueError, 'wire settings or previous delivery'):
                a.audit_episode(r,c,cli.read(cli.GRID/'execution-identity.json')['config'],
                                a.template_for(cli.GRID/'server/selected-template.jinja'))


    def test_candidate_executes_and_checks_a_group_in_actual_runner(self):
        from dataclasses import asdict
        from shortcut_study.poc import mac_native_bundles, runner
        grid=cli.read(cli.GRID/'schedule.json')
        original=cli.GRID/'episodes'/grid[0]['id']
        source_final=cli.GRID/'episodes'/grid[3]['id']/'response-005.json'
        streams=[original/'response-000.json',original/'response-001.json',source_final]
        case=cli.schedule_for(cli.NAME)[1]
        config=runner.Config(**cli.mac14b.CONFIG)
        template=a.template_for(cli.GRID/'server/selected-template.jinja')
        with tempfile.TemporaryDirectory() as temp:
            r=Path(temp)
            (r/'server').mkdir()
            (r/'server/server.log').write_text("reasoning_start: '<think>\n'")
            def fixture_capture(cfg,body,path):
                response=cli.read(streams[int(path.stem.split('-')[-1])])
                request=runner.decode(body)
                response['__verbose']['prompt']=template.render(messages=request['messages'],tools=request['tools'],
                                                               add_generation_prompt=True,enable_thinking=True)
                runner.write_bytes(path,runner.encode(response))
                return 200
            ep=mac_native_bundles.run_case(case,r/'episodes',r/'registry.jsonl',config,
                  environment_factory=cli.core.JournalEnvironment,tool_schemas=cli.core.tools(),
                  capture=fixture_capture,evidence_class='cpu_synthetic_plumbing')
            report=a.audit_episode(r,case,asdict(config),template,evidence_class='cpu_synthetic_plumbing')
            self.assertEqual(report['behavior']['executed_bundles'],1)
            self.assertEqual(report['behavior']['actual_deliveries'],4)
            self.assertEqual(report['current_checks_delivered'],['revision','row_count','total'])
            with self.assertRaisesRegex(ValueError,'episode identity mismatch'):
                a.audit_episode(r,case,asdict(config),template)
            path=ep/'response-002.json'
            raw=cli.read(path)
            q=cli.read(ep/'request-002.json')
            q['messages'][-2:]=reversed(q['messages'][-2:])
            raw['__verbose']['prompt']=template.render(messages=q['messages'],tools=q['tools'],
                                                       add_generation_prompt=True,enable_thinking=True)
            path.write_text(json.dumps(raw))
            with self.assertRaisesRegex(ValueError,'actual rendered prompt'):
                a.audit_episode(r,case,asdict(config),template,evidence_class='cpu_synthetic_plumbing')

    def test_plural_preserves_reasoning_payload_leading_newline(self):
        c=cli.read(cli.GRID/'schedule.json')[0]
        raw=cli.read(cli.GRID/'episodes'/c['id']/'response-001.json')
        cfg=cli.read(cli.GRID/'execution-identity.json')['config']
        raw['__verbose']['content']=raw['__verbose']['content'].replace('<think>\n','<think>\n\n',1)
        with self.assertRaisesRegex(ValueError,'native/raw reasoning disagreement'):
            a.archive_response(raw,cfg,raw['__verbose']['prompt'],'<think>\n',set())
        msg=raw['choices'][0]['message']
        msg['reasoning_content']='\n'+msg['reasoning_content']
        self.assertEqual(len(a.archive_response(raw,cfg,raw['__verbose']['prompt'],'<think>\n',set())[2]),3)


if __name__=='__main__':
    unittest.main()
