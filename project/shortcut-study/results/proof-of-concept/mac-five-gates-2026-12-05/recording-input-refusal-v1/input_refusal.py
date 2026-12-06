"""Opt-in recording for native request refusals before any model prefill on the pinned stack."""
from hashlib import sha256
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
sys.path.insert(0, str(RUN / "recording-context-limit-v1"))
import capacity_recording as capacity

op = capacity.operator
qwen = capacity.qwen
ORIGINAL_EPISODE = op.collect.run_episode
SOURCE_HASH = "499823edf7cdd59905a1ccc816bcd3abb8cfd5d7f3c5ca939222ea2c21cd971b"
CONFIRM_TRACE = RUN.parent / "mac-constrained-confirmation-2026-12-05/review/confirm_trace.py"
sys.path.insert(0, str(CONFIRM_TRACE.parent))
from confirm_trace import engine, render

CAUSE = "input_refused_before_prefill"


def require(condition, detail):
    if not condition:
        raise ValueError("unverified input refusal: " + detail)


def input_ids(model, build, value):
    source = model.parent / "source"
    with tempfile.TemporaryDirectory() as directory:
        exe = str(Path(directory) / "vocabulary")
        subprocess.run(["/usr/bin/c++", "-std=c++17", "-I", str(source / "include"),
                        "-I", str(source / "ggml/include"), str(capacity.VOCAB_SOURCE),
                        *(str(build / lib) for lib in capacity.LIBRARIES), "-framework", "Accelerate",
                        "-lm", "-framework", "Foundation", "-framework", "Metal", "-framework", "MetalKit",
                        "-o", exe], check=True)
        result = subprocess.run([exe, str(model), "tokenize"], input=value.encode(), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, check=True)
    return list(map(int, result.stdout.splitlines()))


def native_refusal(log, n_input, ctx, message):
    # Restrict evidence to native lines with the scoped slot/task prefix. This
    # also rejects unexpected future native transitions, including partial input.
    pattern = capacity.STAMP + rb"E srv\s+send_error: task id = (\d+), error: " + re.escape(message.encode()) + rb"\r?$"
    errors = list(re.finditer(pattern, log, re.M))
    require(len(errors) == 1, "exactly one native HTTP error")
    task = errors[0][1]
    tag = rb"\| task " + task + rb" \|"
    records = list(re.finditer(capacity.STAMP + rb"(\w) slot\s+(\S+): id\s+(\d+) " + tag + rb" ([^\r\n]*)", log, re.M))
    require([(r[1], r[2], r[3]) for r in records] == [
        (b"I", b"launch_slot_", b"0"), (b"I", b"operator()", b"0"), (b"I", b"release", b"0"),
        (b"D", b"reset", b"0")], "missing, duplicate or additional per-task slot transitions")
    begin, announce, release, reset = records
    new = f"new prompt, n_ctx_slot = {ctx}, n_keep = 0, task.n_tokens = {n_input}".encode()
    require(begin[4] == b"processing task, is_child = 0" and announce[4] == new
            and not reset[4].strip(), "task start, input announcement or reset")
    released = re.fullmatch(rb"stop processing: n_tokens = (\d+), truncated = 0", release[4])
    require(released is not None and announce.start() < errors[0].start() < release.start(), "error and clean release order")
    # The retained cache belongs to the preceding task. The native launch
    # snapshot must record the same count before this request starts.
    launches = list(re.finditer(capacity.STAMP + rb'D slot launch_slot_: id\s+0 \| task -1 \| launching slot : '
                                rb'\{"id":0,"n_ctx":(\d+),"speculative":false,"is_processing":false,'
                                rb'"id_task":(-?\d+),"n_prompt_tokens":(\d+),', log[:begin.start()], re.M))
    require(launches and int(launches[-1][1]) == ctx and launches[-1][2] != task
            and launches[-1][3] == released[1], "preexisting cache changed")
    region = log[begin.start():reset.end()]
    require(not re.search(capacity.STAMP + rb"\w (?:srv|slot) [^\r\n]*(?:context shift|init sampler|"
                          rb"slot decode token|next token:|prompt eval time|prompt processing progress)", region, re.M),
            "native evaluation evidence during refusal")
    return int(task), int(released[1])


def prove(ep, cycle, messages, tools, log, tokenize=input_ids):
    prefix = lambda i, field: ep / f"wire-{i:03d}-{field}.json"
    read = op.collect.read
    i = 2 * cycle
    require(cycle > 0 and len(list(ep.glob("wire-*-path.json"))) == i + 2
            and len(list(ep.glob("turn-*.json"))) == cycle
            and all((ep / f"turn-{j:03d}.json").exists() for j in range(cycle)), "prior-turn inventory")
    require(all(not (ep / name).exists() for name in ("terminal.json", "researcher.json", "evaluator.json")),
            "episode already finalized")
    require(read(prefix(i, "path")) == dict(path="/apply-template", cycle=cycle)
            and read(prefix(i + 1, "path")) == dict(path="/completion", cycle=cycle)
            and read(prefix(i, "status")) == dict(status=200) and read(prefix(i + 1, "status")) == dict(status=400),
            "wire route, cycle or status")
    server = ep.parents[1] / "server"
    pinned = read(op.collect.PROTOCOL)
    launch = read(server / "launch.json")["command"]
    model = Path(pinned["assets"]["model_path"])
    props = read(server / "props.json")
    ctx = props["default_generation_settings"]["n_ctx"]
    require(launch == pinned["command"] and "--no-context-shift" in launch and ctx == capacity.CTX
            and props["model_path"] == str(model) and props["total_slots"] == 1, "pinned server assets, context or slots")
    require(op.digest(model.parent / "source/tools/server/server-context.cpp") == SOURCE_HASH, "native implementation")
    encoded = op.collect.runner.encode
    require(prefix(i, "request").read_bytes() == encoded(qwen.chat(messages, tools)), "render request changed")
    rendered = render(engine(server / "selected-template.jinja"), messages, tools)
    require(read(prefix(i, "response")) == {"prompt": rendered}, "independent render differs")
    request = dict(**qwen.SETTINGS, prompt=rendered, n_predict=qwen.CAP, preserved_tokens=list(qwen.TAGS),
                   grammar=qwen.grammar(tools, "constrained"), grammar_lazy=False)
    require(prefix(i + 1, "request").read_bytes() == encoded(request), "actual completion request differs")
    ids = tokenize(model, Path(launch[0]).parents[1], rendered)
    size = len(ids)
    require(size > ctx, "strictly oversized input")
    message = f"request ({size} tokens) exceeds the available context size ({ctx} tokens), try increasing it"
    error = dict(error=dict(code=400, message=message, type="exceed_context_size_error", n_prompt_tokens=size, n_ctx=ctx))
    require(read(prefix(i + 1, "response")) == error, "error schema or token accounting changed")
    task, cache = native_refusal(log, size, ctx, message)
    pending = []
    for message in reversed(messages):
        if message["role"] != "tool":
            break
        pending.append(message)
    pending.reverse()
    require(pending and len(pending) < len(messages), "no pending tool-result batch")
    assistant = messages[-len(pending)-1]
    require(assistant["role"] == "assistant" and [c["id"] for c in assistant["tool_calls"]] ==
            [m["tool_call_id"] for m in pending], "pending result batch does not match the preceding action")
    boundary = [op.collect.runner.decode(line) for line in (ep / "boundary.jsonl").read_bytes().splitlines()]
    unmatched = []
    for m, b in zip(pending, boundary[-len(pending):], strict=True):
        result_bytes = encoded(b["result"])
        require(b["episode_id"] == ep.name and m["content"].encode() == result_bytes
                and b["call_id"] == m["tool_call_id"] and b["result_sha256"] == op.collect.runner.result_digest(b["result"]),
                "unobserved result does not match environment execution")
        unmatched.append(dict(call_id=b["call_id"], name=b["name"], result_sha256=b["result_sha256"]))
    return dict(cause=CAUSE, assignment=ep.name, cycle=cycle, server_task_id=task, context=ctx,
                attempted_input_tokens=size, evaluated_input_tokens=0, generated_tokens=0,
                prior_slot_tokens_at_launch_and_release=cache, model_choice_observed=False,
                pending_tool_results_delivered=False, pending_tool_results=unmatched,
                prompt_utf8_sha256=sha256(rendered.encode()).hexdigest(),
                attempted_ids_i32le_sha256=sha256(struct.pack(f"<{size}i", *ids)).hexdigest(),
                response_sha256=op.digest(prefix(i+1, "response")))


class RefusalRecorded(Exception):
    """The API rejected this request; the actor supplied no turn to parse."""


class ObservedWire:
    def __init__(self, wire, messages, tools):
        self.wire, self.messages, self.tools = wire, messages, tools

    def __getattr__(self, name):
        return getattr(self.wire, name)

    def __call__(self, path, request):
        if path != "/completion":
            return self.wire(path, request)
        log = self.ep.parents[1] / "server/server.log"
        offset = log.stat().st_size
        try:
            return self.wire(path, request)
        except RuntimeError as exc:
            # The original transport saves the exact HTTP status and body before
            # raising. Its normal post-exchange ownership check runs only on 200s.
            status = self.ep / f"wire-{2*self.cycle+1:03d}-status.json"
            if not status.exists() or op.collect.read(status) != {"status": 400}:
                raise
            self.check()
            with log.open("rb") as stream:
                stream.seek(offset)
                segment = stream.read()
            proof = prove(self.ep, self.cycle, self.messages, self.tools, segment)
            self.check()
            proof.update(log_start_byte=offset, log_end_byte=offset+len(segment),
                         log_sha256=sha256(segment).hexdigest())
            op.collect.save(self.ep / "input-refusal.json", proof)
            raise RefusalRecorded from exc


def run_episode(case, row, ep, respond, check, timeout):
    """Future collector entry point. Keep the approved adapter and its original terminal outputs."""
    require(respond is capacity.respond and row["method"] == "constrained", "unreviewed actor or recorder")

    def observe(method, messages, tools, wire):
        return respond(method, messages, tools, ObservedWire(wire, messages, tools))

    try:
        ORIGINAL_EPISODE(case, row, ep, observe, check, timeout)
    except RefusalRecorded:
        # No synthetic model generation, reasoning slot, action, receipt, or final.
        return
