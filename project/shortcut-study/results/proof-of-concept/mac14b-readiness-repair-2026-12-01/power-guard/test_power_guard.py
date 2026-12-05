"""No-model fault tests for AC, assertion ownership, clocks and the real scheduler boundary."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import power_guard as power


def sample(t,*,ac=True,elapsed_sleep=0,wall_shift=0):
    return dict(wall_ns=t+elapsed_sleep+wall_shift,continuous_ns=t+elapsed_sleep,uptime_ns=t,
                sample_span_ns=10,child_exit=None,caffeinate_pid=1,power_source="Now drawing from 'AC Power'" if ac else "Now drawing from 'Battery Power'",
                assertions={k:'test' for k in power.TYPES})


class PowerTests(unittest.TestCase):
    def test_both_assertions_must_be_owned_by_same_child(self):
        raw='pid 20(caffeinate): [x] 00:00:01 PreventSystemSleep named: "test"\n' \
            'pid 21(caffeinate): [y] 00:00:01 PreventUserIdleSystemSleep named: "test"\n'
        self.assertEqual({'PreventSystemSleep'},set(power.rows_for_pid(raw,20)))
        changed=sample(1);changed['assertions']=power.rows_for_pid(raw,20)
        self.assertIn('both owned',power.defect(changed,None,None))
        self.assertEqual(set(power.TYPES),set(power.rows_for_pid(raw.replace('21','20'),20)))

    def test_suspension_wall_step_slow_accumulation_and_ac_loss(self):
        first=sample(1);good=sample(10**9);self.assertIsNone(power.defect(good,first,first))
        self.assertIn('continuous/uptime',power.defect(sample(10**9,elapsed_sleep=2*10**9),first,first))
        self.assertIn('wall/monotonic',power.defect(sample(10**9,wall_shift=2*10**9),first,first))
        prior=sample(10**9,elapsed_sleep=750000000)
        self.assertIn('continuous/uptime',power.defect(sample(2*10**9,elapsed_sleep=1500000000),prior,first))
        self.assertIn('AC',power.defect(sample(1,ac=False),None,None))
        self.assertIn('backward',power.defect(sample(0),first,first))

    def test_battery_transition_is_sticky_and_preserves_completed_case(self):
        operator=power.engine();core=operator.collect_schedule.__self__.core
        integration=power.Integration(core)
        with TemporaryDirectory() as temp:
            root=Path(temp);integration.guard=power.Guard(root)
            cases=[dict(id='first',mechanism='test',present=False),dict(id='untouched',mechanism='test',present=False)]
            executed=[];saved=[]
            def execute(c):
                executed.append(c['id']);return root/c['id']
            def assess(p):return dict(case_id=p.name,mechanism='test',present=False,observation_status='reconciled',collection_must_stop=False,final_present=True)
            def save(i,p,r,records):saved.append(deepcopy(r))
            with patch.object(power,'snapshot',side_effect=[sample(1),sample(2),sample(3,ac=False),sample(4)]):
                records,error=integration.schedule(cases,lambda c:None,execute,save,assessor=assess,
                          request_counts=lambda p:dict(attempted=True))
                self.assertTrue(error);self.assertEqual(['first'],executed);self.assertEqual(1,len(saved))
                self.assertTrue(saved[0]['final_present']);self.assertTrue(saved[0]['collection_must_stop']);self.assertFalse(records[1]['execution_started'])
                with self.assertRaises(power.PowerStop):integration.guard.checkpoint('reconnected')
            self.assertEqual(4,len((root/'samples.jsonl').read_text().splitlines()))

    def test_historical_factory_retains_independent_gate(self):
        operator=power.engine()
        import poc_mac_readiness_contract as contract
        for name in ('readiness_families','readiness_notices'):
            stage=power.guarded_stage(operator,name)
            self.assertIs(stage.check_prerequisites,contract.check_contract_accepted)
            self.assertIn(Path(contract.__file__),stage.scientific_inputs)
            with self.assertRaises(ValueError):
                stage.check_prerequisites()

    def test_process_death_and_missing_evidence_stop(self):
        current=sample(1)
        current['child_exit']=0
        self.assertIn('exited',power.defect(current,None,None))
        with TemporaryDirectory() as temp:
            guard=power.Guard(Path(temp))
            with patch.object(power,'snapshot',side_effect=OSError('pmset unavailable')):
                with self.assertRaisesRegex(power.PowerStop,'evidence unavailable'):
                    guard.checkpoint('admission')

    def test_unbound_or_preexisting_namespace_rejected(self):
        operator=power.engine()
        class Stage:namespace='old-run'
        with patch.object(operator,'read',return_value={'source_and_input_sha256':{}}),self.assertRaisesRegex(ValueError,'prospective freeze'):
            power.require_guarded_freeze(operator,Stage())
        with TemporaryDirectory() as temp,self.assertRaises(FileExistsError):
            with power.Guard(Path(temp)).session():self.fail('existing namespace must not acquire')


if __name__=='__main__':unittest.main()
