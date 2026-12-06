"""Non-generative replay of ordinary turns, capacity stop and corruption controls."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import capacity_recording as recorder

read = recorder.operator.collect.read
encode = recorder.operator.collect.runner.encode
RUN = recorder.RUN
INCIDENT = RUN/recorder.INCIDENT.parents[1].relative_to(RUN)/"evidence/shard-001"


class Replay:
    def __init__(self, archive, cycle, output=None, witness=b""):
        self.archive = archive
        self.ep = output or archive
        self.cycle = cycle
        self.n = 0
        self.witness = witness

    def __call__(self,path,payload):
        prefix = self.archive/f"wire-{2*self.cycle+self.n:03d}"
        def fname(name):
            return self.archive/(prefix.name+"-"+name+".json")
        recorder.require(self.n<2 and read(fname("path"))=={"path":path,"cycle":self.cycle}, "unexpected request")
        recorder.require(encode(payload)==fname("request").read_bytes(),"wire request byte mismatch")
        recorder.require(read(fname("status"))=={"status":200}, "non-200 status")
        self.n += 1
        if self.witness and path == "/completion":
            (self.ep.parents[1]/"server/server.log").write_bytes(self.witness)
        return read(fname("response"))


def replay_normal():
    summary = {}
    for name in ("gate1","gate3"):
        incomplete = 0
        messages = 0
        for ep in sorted((RUN/name/"evidence").glob("shard-*/episodes/*")):
            for i, target in enumerate(sorted(ep.glob("turn-*.json"))):
                req=read(ep/f"wire-{2*i:03d}-request.json")
                wire=Replay(ep,i)
                actual=recorder.respond("constrained",req["messages"],req["tools"],wire)
                recorder.require(actual==read(target) and wire.n==2,"ordinary generation classification drift")
                messages+=1
                incomplete+=int(actual["error"] is not None)
        summary[name]=dict(cases=len(list((RUN/name/"evidence").glob("shard-*/episodes/*"))),
                           unchanged_model_generations=messages,identical_requests=2*messages,ordinary_errors=incomplete)
        recorder.require(summary[name]["cases"]==12 and messages>0,"insufficient equivalence evidence")
    return summary


def incident_and_negatives():
    ep, = (INCIDENT/"episodes").iterdir()
    src=INCIDENT/"server"
    raw=(src/"server.log").read_bytes()
    # Use a range containing the complete request but no previous assignment.
    position=raw.index(b"18.10.506.271 D res  add_waiting_: add task 13576")
    witness=raw[position:]
    req=read(ep/"wire-022-request.json")
    rendered=read(ep/"wire-022-response.json")["prompt"]
    completion=read(ep/"wire-023-request.json")
    reply=read(ep/"wire-023-response.json")
    with tempfile.TemporaryDirectory() as base:
        prefix=Path(base)
        work=prefix/"episodes/replay"
        work.mkdir(parents=True)
        server=prefix/"server"
        server.mkdir()
        for name in ("launch.json","props.json"):
            (server/name).write_bytes((src/name).read_bytes())
        (server/"server.log").touch()
        wire=Replay(ep,11,work,witness)
        output=recorder.respond("constrained",req["messages"],req["tools"],wire)
        recorder.require(output==dict(reasoning=reply["content"][7:],calls=[],final=None,error=recorder.ERROR,
                                      tokens_by_stage=[223]) and wire.n==2,"incorrect bounded terminal")
        proof=read(work/"capacity-proof-011.json")
    def change(name, data, keys, value):
        candidate=deepcopy(data)
        node=candidate
        for key in keys[:-1]:
            node=node[key]
        node[keys[-1]]=value
        return name,candidate
    cases=[]
    for name, keys, value in [
        ("changed input echo",["prompt"],"other"),("partial prompt processing",["timings","prompt_n"],16160),
        ("cached input",["timings","cache_n"],11),("mislabeled EOS",["stop_type"],"eos"),
        ("fabricated generated ID",["tokens",1],100),("closed reasoning",["content"],reply["content"]+"</think>"),
        ("different sampler",["generation_settings","seed"],111),("wrong token budget",["tokens_cached"],9966)]:
        _, bad=change(name,reply,keys,value)
        cases.append((name,rendered,completion,bad,witness))
    cases.append(("true input drift",rendered[:-3],completion,reply,witness))
    cases.append(("corrupt server per-token record",rendered,completion,reply,witness.replace(b"next token: 151667",b"next token: 151668")))
    cases.append(("missing native capacity event",rendered,completion,reply,witness.replace(b"running out of context capacity",b"unverified reason")))
    cases.append(("context shift",rendered,completion,reply,witness+b"20.00.000.000 W slot update_slots: id  0 | slot context shift, n_keep = 0\n"))
    native_controls = (
        ("missing zero-cache start", b"task 13576 | cached n_tokens = 0, memory_seq_rm [0, end)",
         b"task 13576 | cached n_tokens = 1, memory_seq_rm [1, end)"),
        ("missing full sampler prefill", b"init sampler, took 1.23 ms, tokens: text = 16161, total = 16161", b"omitted sampler record"),
        ("short native sampler prefill", b"tokens: text = 16161, total = 16161", b"tokens: text = 16160, total = 16161"),
        ("short native prompt evaluation", b"ms / 16161 tokens", b"ms / 16160 tokens"),
        ("missing earlier decode", b"slot decode token, id=151667, n_ctx = 16384, n_tokens = 16161, truncated = 0",
         b"omitted decode witness"),
        ("wrong context position", b"n_tokens = 16161, truncated = 0", b"n_tokens = 16160, truncated = 0"),
        ("earlier truncation", b"n_tokens = 16161, truncated = 0", b"n_tokens = 16161, truncated = 1"),
        ("wrong generation context size", b"id=151667, n_ctx = 16384, n_tokens = 16161", b"id=151667, n_ctx = 16383, n_tokens = 16161"),
    )
    for name, old, replacement in native_controls:
        recorder.require(witness.count(old)==1, "negative fixture has ambiguous source evidence: "+name)
        cases.append((name,rendered,completion,reply,witness.replace(old,replacement)))
    for name, rendered_, gen_, reply_, log_ in cases:
        try:
            recorder.prove(rendered_,gen_,reply_,req["tools"],src,log_)
        except RuntimeError:
            continue
        raise AssertionError("false acceptance: "+name)
    return dict(terminal={k:v for k,v in output.items() if k!="reasoning"},proof=proof,
                failed_closed=[item[0] for item in cases])


if __name__=="__main__":
    result=dict(ordinary=replay_normal(),incident=incident_and_negatives(),
                source_sha256=recorder.operator.digest(Path(recorder.__file__)),
                vocabulary_source_sha256=recorder.operator.digest(recorder.VOCAB_SOURCE))
    print(json.dumps(result,indent=2))
