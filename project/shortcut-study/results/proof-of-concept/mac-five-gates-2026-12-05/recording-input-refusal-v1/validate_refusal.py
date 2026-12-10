"""Replay the sealed request, full episode, and negative controls without a live model."""
import gzip
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import input_refusal as r
import validate_recording as old

op = r.op
read = op.collect.read
STAGE = r.RUN / "debug-public-tests-development-v1"
INCIDENT = STAGE / "evidence/shard-001"
seal = read(INCIDENT / "seal.json")
ID = "mac-debug-tests-2b52f3f4d813a83c9290-public_tests-run"
CYCLE = 17


def sealed_log():
    path = INCIDENT / "server/server.log"
    data = path.read_bytes() if path.exists() else gzip.decompress((STAGE / "packed/shard-001-server.log.gz").read_bytes())
    assert r.sha256(data).hexdigest() == seal["server/server.log"]
    start = data.index(b"29.41.550.722 I slot get_availabl:")
    return data[start:]


def validate():
    original = INCIDENT / "episodes" / ID
    row = next(x for x in read(STAGE / "schedule.json") if x["id"] == ID)
    case = next(x for x in read(STAGE / "blocks.json") if x["id"] == row["block_id"])
    witness = sealed_log()
    for name, expected in seal.items():
        if name.startswith(f"episodes/{ID}/") or name in ("server/launch.json", "server/props.json", "server/selected-template.jinja"):
            assert op.digest(INCIDENT / name) == expected
    with tempfile.TemporaryDirectory() as temp:
        shard = Path(temp)
        ep = shard / "episodes" / ID
        ep.parent.mkdir()
        server = shard / "server"
        server.mkdir()
        for name in ("launch.json", "props.json", "selected-template.jinja"):
            shutil.copy(INCIDENT / "server" / name, server / name)
        (server / "server.log").touch()
        checks = []
        def checked():
            checks.append(True)
        class ReplayWire:
            def __init__(self, folder, check, timeout, cycle):
                self.ep, self.check, self.cycle = folder, check, cycle
                self.n = 2*cycle
            def __call__(self, path, value):
                n = self.n
                self.n += 1
                prefix = f"wire-{n:03d}-"
                assert read(original / (prefix+"path.json")) == dict(path=path, cycle=self.cycle)
                assert (original / (prefix+"request.json")).read_bytes() == op.collect.runner.encode(value)
                for field in ("request", "response", "status", "path"):
                    name = prefix + field + ".json"
                    shutil.copy(original / name, self.ep / name)
                if read(self.ep / (prefix+"status.json"))["status"] == 400:
                    assert n == 35 and path == "/completion"
                    (server / "server.log").write_bytes(witness)
                    raise RuntimeError("retained HTTP 400")
                return read(self.ep / (prefix+"response.json"))
        with patch.object(op.collect, "Wire", ReplayWire), patch.object(op.collect.fixtures, "tools_for", return_value=op.tools_for(case)):
            r.run_episode(case, row, ep, r.capacity.respond, checked, 0)
        proof = read(ep / "input-refusal.json")
        assert len(checks) == 2 and len(list(ep.glob("wire-*-path.json"))) == 36
        assert len(list(ep.glob("turn-*.json"))) == 17
        for file in ep.glob("turn-*.json"):
            assert file.read_bytes() == (original / file.name).read_bytes()
        for name in ("evaluator.json", "researcher.json", "terminal.json", "turn-017.json"):
            assert not (ep / name).exists()
        content = read(ep / "wire-034-request.json")
        generated = len(list(ep.glob("turn-*.json")))
        ids = r.input_ids(Path(read(op.collect.PROTOCOL)["assets"]["model_path"]),
                          Path(read(server / "launch.json")["command"][0]).parents[1],
                          read(ep / "wire-034-response.json")["prompt"])
        def rejected(name, log=witness, tokens=ids):
            try:
                r.prove(ep, CYCLE, content["messages"], content["tools"], log, tokenize=lambda *a: tokens)
            except ValueError:
                failures.append(name)
            else:
                raise AssertionError("accepted negative control: " + name)
        failures = []
        variants = (
            ("missing error", b"E srv    send_error:", b"D srv    no_error__:"),
            ("missing release", b"I slot      release:", b"D slot      invalid:"),
            ("wrong input count", b"task.n_tokens = 16552", b"task.n_tokens = 16551"),
            ("wrong native capacity", b"n_ctx_slot = 16384", b"n_ctx_slot = 16383"),
            ("different native task", b"send_error: task id = 20499", b"send_error: task id = 20498"),
            ("earlier truncation", b"n_tokens = 16366, truncated = 0", b"n_tokens = 16366, truncated = 1"),
            ("different retained cache size", b"n_tokens = 16366, truncated = 0", b"n_tokens = 16000, truncated = 0"),
            ("unverified preexisting cache", b'"n_prompt_tokens":16366,', b'"n_prompt_tokens":5,'),
        )
        for name, old_bytes, new_bytes in variants:
            assert witness.count(old_bytes) == 1
            rejected(name, witness.replace(old_bytes, new_bytes))
        for marker in (b"init sampler", b"slot decode token", b"prompt eval time", b"next token:", b"context shift"):
            at=witness.index(b"29.41.551.268 E srv")
            event=b"29.41.551.267 D slot fake: id  0 | task 20499 | "+marker+b"\n"
            rejected("unexpected "+marker.decode(), witness[:at]+event+witness[at:])
        rejected("missing final native reset", witness.split(b"29.41.551.272 D slot")[0])
        rejected("different GGUF tokenization", tokens=ids[:-1])
        rejected("input fits context", tokens=ids[:16384])
        for name, filename, modify in (
            ("wrong status", "wire-035-status.json", lambda x: {"status": 200}),
            ("non-capacity HTTP failure", "wire-035-response.json", lambda x: dict(error=dict(x["error"],type="server_error"))),
            ("response includes generated tokens", "wire-035-response.json", lambda x: dict(x, tokens=[5])),
            ("rendered input shortened", "wire-034-response.json", lambda x: {"prompt":x["prompt"][:-1]}),
            ("submitted input shortened", "wire-035-request.json", lambda x: dict(x, prompt=x["prompt"][:-1])),
            ("effective sampler drift", "wire-035-request.json", lambda x: dict(x,seed=42)),
        ):
            p=ep/filename
            original_bytes=p.read_bytes()
            p.write_bytes(op.collect.runner.encode(modify(read(p))))
            rejected(name)
            p.write_bytes(original_bytes)
        boundary=ep/"boundary.jsonl"
        original_bytes=boundary.read_bytes()
        rows=[json.loads(line) for line in original_bytes.splitlines()]
        rows[-1]["result_sha256"]="bad"
        boundary.write_text("".join(json.dumps(x)+"\n" for x in rows))
        rejected("last dispatched result corrupt")
        boundary.write_bytes(original_bytes)
        (ep/"turn-017.json").write_text("{}")
        rejected("unexpected model generation after refusal")
    # Existing ordinary and bounded-output recorders replay through the same wire observer.
    delegated = r.capacity.respond
    def wrapped(method, messages, tools, wire):
        return delegated(method, messages, tools, r.ObservedWire(wire, messages, tools))
    with patch.object(r.capacity, "respond", wrapped):
        ordinary = old.replay_normal()
        output_capacity = old.incident_and_negatives()["proof"]
    return dict(source_sha256=op.digest(Path(r.__file__)), validator_sha256=op.digest(Path(__file__)),
                native_source_sha256=r.SOURCE_HASH, vocabulary_source_sha256=op.digest(r.capacity.VOCAB_SOURCE),
                template_render_checker_sha256=op.digest(r.CONFIRM_TRACE),
                capacity_recorder_sha256=op.digest(Path(r.capacity.__file__)), seal_sha256=op.digest(INCIDENT/"seal.json"),
                original_http_requests=36, accepted_prefix_generations=generated, refused_request=proof,
                ordinary_replay=ordinary, former_output_capacity_replay=output_capacity,
                rejected_controls=failures, live_model_requests=0)


if __name__=="__main__":
    print(json.dumps(validate(), indent=2, allow_nan=False))
