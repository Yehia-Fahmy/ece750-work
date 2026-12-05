"""Exercise single-use markers, sealed evidence, recovery and a completed shard offline."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import operator_gate as op


class OfflineAcquisition(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.directory = self.base/"qualification"
        self.gate = self.directory/"gate1"
        self.gate.mkdir(parents=True)
        op.collect.save(self.gate/"freeze.json",{"fixture":True})
        self.rows, self.blocks = op.table("gate1")
        self.cert = {"freeze_sha256":op.digest(self.gate/"freeze.json")}
        self.registry = self.base/"registry"
        for target, value in [
            ("HERE",self.directory),("ROOT",self.base),
            ("table",lambda _: (self.rows,self.blocks)),
            ("release",lambda _: self.cert),("committed",lambda _:None),
            ("git",lambda *args:b"fixture"),("registry_dir",lambda:self.registry),
        ]:
            guard = patch.object(op,target,value)
            guard.start()
            self.addCleanup(guard.stop)
        guard = patch.object(op.collect.access, "power_engine", return_value=(self,None))
        guard.start()
        self.addCleanup(guard.stop)
        guard = patch.object(op.collect, "server", self.server)
        guard.start()
        self.addCleanup(guard.stop)

    @contextmanager
    def idle_assertion(self, _):
        yield lambda:None

    @contextmanager
    def server(self, method, path):
        self.assertEqual(method,"constrained")
        path.mkdir()
        (path/"server.log").write_bytes(b"offline bytes")
        from types import SimpleNamespace
        yield SimpleNamespace(timeout_seconds=1),lambda:None

    def simulate_episode(self, block, row, folder, respond, check, timeout):
        folder.mkdir()
        self.assertEqual(op.qwen.respond,respond)
        self.assertEqual(1,timeout)
        self.assertEqual((self.registry/row["id"]).is_file(),True)
        op.collect.save(folder/"terminal.json",{"id":row["id"]})

    def test_sealed_shard_rejects_repeat_and_detects_tampering(self):
        with patch.object(op.collect,"run_episode",self.simulate_episode):
            op.live("gate1",1)
            with self.assertRaisesRegex(ValueError,"previously reserved"):
                op.live("gate1",1)
        slot=self.gate/"evidence/shard-001"
        op.verify_inventory(slot)
        log=slot/"server/server.log"
        log.unlink()
        op.pack(slot,restore=True)
        self.assertEqual(log.read_bytes(),b"offline bytes")
        log.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"inventory mismatch"):
            op.verify_inventory(slot)
        with self.assertRaisesRegex(ValueError,"inventory mismatch"):
            op.live("gate1",2)

    def test_only_independently_released_suffix_can_resume(self):
        def interrupt(*args):
            self.simulate_episode(*args)
            raise RuntimeError("injected stop")
        with patch.object(op.collect,"run_episode",interrupt):
            with self.assertRaisesRegex(RuntimeError,"injected stop"):
                op.live("gate1",1)
        with self.assertRaisesRegex(ValueError,"continuation required"):
            op.live("gate1",2)
        first=self.gate/"evidence/shard-001"
        op.verify_inventory(first)
        self.assertTrue((first/"interruption.json").exists())
        with self.assertRaises(FileNotFoundError):
            op.live("gate1",1,restart=1)
        self.create_continuation(first)
        with patch.object(op.collect,"run_episode",self.simulate_episode):
            op.live("gate1",1,restart=1)
            op.live("gate1",2)
        self.assertEqual({p.name for p in self.registry.iterdir()},{row["id"] for row in self.rows[:6]})
        suffix=self.gate/"evidence/shard-001-r01"
        self.assertEqual({p.name for p in (suffix/"episodes").iterdir()},{r["id"] for r in self.rows[1:3]})

    def create_continuation(self,first):
        recovery=self.gate/"recovery"
        recovery.mkdir()
        op.collect.save(recovery/"shard-001-r01.json",dict(accepted=True,reviewer="offline",
                    gate="gate1",freeze_sha256=self.cert["freeze_sha256"],
                    seals={"shard-001":op.digest(first/"seal.json")},
                    consumed_ids=[self.rows[0]["id"]],untouched_ids=[r["id"] for r in self.rows[1:3]]))


if __name__=="__main__":
    unittest.main()
