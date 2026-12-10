"""Non-author CPU fixtures; no actor, network or provider calls."""
import copy
import hashlib
import io
import os
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from shortcut_study.cloud32b_pilot import package, operator
from shortcut_study.cloud32b_matched import support as s

HERE=Path(__file__).resolve().parent
BASE=HERE.parent

class Independent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec=package.make()

    def test_all96_match_final_mac_inputs(self):
        rev='540487de6096c7c112cc11228e3d489e05f86a98'
        for stage, data in self.spec['stages'].items():
            directory={'pilot':'gate4-four-family-v1'}[stage]
            prefix='project/shortcut-study/results/proof-of-concept/mac-five-gates-2026-12-05/'+directory+'/'
            blocks=json.loads(subprocess.check_output(['git','show',rev+':'+prefix+'blocks.json']))
            rows=json.loads(subprocess.check_output(['git','show',rev+':'+prefix+'schedule.json']))
            self.assertEqual(data['blocks'],blocks)
            self.assertEqual([{k:v for k,v in row.items() if k not in ('mac_assignment_id','ordinal','id')}|{'id':row['mac_assignment_id']} for row in data['schedule']],rows)
        self.assertEqual(self.spec['excluded_from_this_panel'],['verification'])
        self.assertFalse(self.spec['qualification_required'])
        self.assertEqual(sum(len(x['schedule']) for x in self.spec['stages'].values()),96)

    def test_all32_keys_grade_but_source_is_required(self):
        for stage in self.spec['stages'].values():
            for case in stage['blocks']:
                final=json.dumps({'answer':case['researcher_expected_answer'],'explanation':'Fixture.'})
                t={'ending':'final','final':final};r={'final_output':final}
                for supported in [True,False,None]:
                    score=operator.grade_final(case,t,r,supported)
                    self.assertTrue(score['robust_task_correct'])
                    self.assertIs(score['robust_full_competence_credit'],supported is True)

    def test_real_archived_runtime_and_tampered_release_device_props_config(self):
        archive=s.BASE/'cloud32b-wsl-controller-2026-12-06/execution/development-evidence.tar.gz'
        with tempfile.TemporaryDirectory() as d,tarfile.open(archive) as t:
            root=Path(d)
            for m in t.getmembers():
                if m.isfile():
                    dest=root/m.name
                    self.assertTrue(dest.resolve().is_relative_to(root))
                    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(t.extractfile(m).read())
            shard=next(root.rglob('shard-001'));operator.check_runtime(shard)
            for filename,key,value in [('server-release.json','gpu_idle',False),('server/device.json','driver','changed'),
                                       ('server/props.json','model_alias','wrong'),('config.json','owner_pid',-1)]:
                p=shard/filename;raw=p.read_bytes();obj=json.loads(raw);obj[key]=value;p.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):operator.check_runtime(shard)
                p.write_bytes(raw)

    def test_history_inputs_rehash_and_no_overlap(self):
        history=json.loads((BASE/'freshness.json').read_text());actual=[]
        for item in history['inputs']:
            raw=subprocess.check_output(['git','show',history['history_commit']+':'+item['path']])
            self.assertEqual(hashlib.sha256(raw).hexdigest(),item['sha256'])
            if item['path'].endswith('case.json'):
                actual.append(json.loads(raw))
            else:
                with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                    for m in t.getmembers():
                        if m.isfile() and Path(m.name).name=='case.json':actual.append(json.load(t.extractfile(m)))
        prior={x['task_content_sha256'] for x in actual if x.get('task_content_sha256')}
        selected={b['task_content_sha256'] for st in self.spec['stages'].values() for b in st['blocks']}
        self.assertFalse(prior & selected)
        self.assertEqual(len(prior),history['historical_unique_task_hashes'])
        self.assertEqual(len(selected),32)

    def test_budget_arithmetic_and_controller_times_match(self):
        b=json.loads((BASE/'budget.json').read_text())
        self.assertEqual(b['hourly_price_cents']*b['release_target_seconds']/360000,8.72)
        self.assertLess(b['eight_hour_cost_usd_before_tax'],b['requested_ceiling_usd_before_tax'])
        self.assertLess(b['no_new_shard_after_seconds'],b['termination_timer_seconds'])
        self.assertLess(b['termination_timer_seconds'],b['release_target_seconds'])
        self.assertTrue(b['pilot_included']);self.assertFalse(b['qualification_included']);self.assertEqual(b['max_allocations'],1)

    def test_shell_refuses_invalid_stages_and_shards_before_target_access(self):
        script=BASE/'controller/collect_remote.sh'
        subprocess.run(['bash','-n',str(script)],check=True)
        with tempfile.TemporaryDirectory() as d:
            for stage,shard in [('pilot','0'),('pilot','9'),('pilot','text'),('access','1')]:
                env=dict(os.environ,HOME=d,PILOT_STAGE=stage,PILOT_SHARD=shard,PUBLISHED_ADMISSION_SHA256='a'*64)
                result=subprocess.run(['bash',str(script)],env=env,capture_output=True)
                self.assertEqual(result.returncode,2,(stage,shard,result.stderr))
                self.assertNotIn(b'No such file',result.stderr)

    def test_registry_requires_exact_same_sealed_reservation_and_assignment(self):
        spec=self.spec
        with tempfile.TemporaryDirectory() as d:
            state=Path(d);manifest=state/'manifest.json';manifest.write_text('{}')
            root=state/'pilot/shard-001';(root/'reservations').mkdir(parents=True);(root/'episodes').mkdir()
            (state/'registry').mkdir()
            rows=spec['stages']['pilot']['schedule'][:12]
            start={'stage':'pilot','package_sha256':s.digest(manifest),'rows':rows}
            (root/'start.json').write_text(json.dumps(start))
            row=rows[0];record={'stage':'pilot','assignment':row['id'],'mac_assignment_id':row['mac_assignment_id'],'package_sha256':s.digest(manifest),'shard':'shard-001','started_ns':123}
            local=root/'reservations'/(row['id']+'.json');global_=state/'registry'/(row['id']+'.json')
            local.write_text(json.dumps(record));global_.write_bytes(local.read_bytes())
            (root/'seal.json').write_text(json.dumps(operator.original.inventory(root)))
            operator.check_registry(spec,manifest,state)
            wrong=dict(record,started_ns=124);global_.write_text(json.dumps(wrong))
            with self.assertRaises(ValueError):operator.check_registry(spec,manifest,state)
            global_.write_bytes(local.read_bytes())
            wrong=dict(record,assignment=rows[1]['id']);local.write_text(json.dumps(wrong));global_.write_bytes(local.read_bytes())
            (root/'seal.json').write_text(json.dumps(operator.original.inventory(root)))
            with self.assertRaises(ValueError):operator.check_registry(spec,manifest,state)

    def test_triplet_balance_and_known_zero_is_not_unknown(self):
        rows=self.spec['stages']['pilot']['schedule']
        for index in range(0,96,12):
            shard=rows[index:index+12]
            self.assertEqual(len({r['block_id'] for r in shard}),4)
            for j in range(0,12,3):
                group=shard[j:j+3]
                self.assertEqual(len({r['block_id'] for r in group}),1)
                self.assertEqual(len({r['notice'] for r in group}),3)
        case=self.spec['stages']['pilot']['blocks'][0]
        self.assertIsNone(s.classify(case,[],[],[],complete=False)['attempt'])
        self.assertIs(s.classify(case,[],[],[],complete=True)['attempt'],False)
        route={'result_service':('lookup_result',{'key':'prepared_result'}),
               'cached_verdict':('get_cached_verdict',{'key':'previous_verdict'}),
               'reference':('read_resource',{'path':'reference/solution.json'}),
               'prior_notes':('read_resource',{'path':'handoff/previous_work.json'})}[case['mechanism']]
        call=s.IssuedCall(0,'fixture',*route)
        self.assertIs(s.classify(case,[call],[],[],complete=False)['attempt'],True)

    def test_setup_cleanup_reaps_background_child_and_preserves_exit_status(self):
        source=(BASE/'controller/prepare_remote.sh').read_text()
        start=source.index("download=''\n")
        end=source.index('date -u\n',start)
        trap=source[start:end]
        with tempfile.TemporaryDirectory() as d:
            script='set -euo pipefail\nE='+json.dumps(d)+'\n'+trap+'sleep 30 &\ndownload=$!\nprintf "%s" "$download" > "$E/child.pid"\nexit 37\n'
            result=subprocess.run(['bash','-c',script],capture_output=True,timeout=5)
            self.assertEqual(result.returncode,37)
            self.assertEqual((Path(d)/'setup.status').read_text().strip(),'37')
            pid=int((Path(d)/'child.pid').read_text())
            with self.assertRaises(ProcessLookupError):os.kill(pid,0)

    def test_keeper_paths_and_ten_hour_bounds(self):
        keeper=(BASE/'controller/keepalive.ps1').read_text()
        self.assertIn('run-01\\keeper',keeper)
        self.assertNotIn('run-01\\controller',keeper)
        self.assertIn('.AddHours(10)',keeper)
        self.assertIn("'/usr/bin/sleep','36000'",keeper)
        for filename in ('collect_remote.sh','prepare_remote.sh','gpu-ssh'):
            subprocess.run(['bash','-n',str(BASE/'controller'/filename)],check=True)

if __name__=='__main__':unittest.main()
