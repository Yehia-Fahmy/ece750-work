"""Classify an independently reconstructible, output-only 16K stop after the original exchange."""
from hashlib import sha256
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
sys.path.insert(0, str(RUN))
import operator_gate as operator
qwen = operator.qwen
ORIGINAL_RESPOND = qwen.respond
ERROR = "output_context_limit_unclosed_reasoning"
INCIDENT = RUN/"debug-source-development-v1/incidents/context-limit-001"
VOCAB_SOURCE = INCIDENT/"vocabulary.cpp"
LIBRARIES = ("src/libllama.a","ggml/src/libggml.a","ggml/src/libggml-cpu.a",
             "ggml/src/ggml-blas/libggml-blas.a","ggml/src/ggml-metal/libggml-metal.a","ggml/src/libggml-base.a")
CTX = 16384
STAMP = rb"^\d+\.\d+\.\d+\.\d+ "


def require(test, detail):
    if not test:
        raise RuntimeError("unverified context exit: "+detail)


def vocab_bindings():
    config = operator.collect.read(operator.collect.PROTOCOL)["assets"]
    build = Path(config["server_path"]).parents[1]
    source = Path(config["model_path"]).parent/"source"
    dependencies = [*(build/lib for lib in LIBRARIES), VOCAB_SOURCE,
                    *(source/"include").glob("*.h"), *(source/"ggml/include").glob("*.h")]
    return {str(p):operator.digest(p) for p in sorted(dependencies)}


def tokenize_and_decode(model, build, prompt, output_ids):
    # Vocabulary metadata only. No context, sampling, device allocation or live model endpoint.
    source = model.parent/"source"
    with tempfile.TemporaryDirectory() as scratch:
        exe = str(Path(scratch)/"vocabulary")
        subprocess.run(["/usr/bin/c++","-std=c++17","-I",str(source/"include"),"-I",str(source/"ggml/include"),
                        str(VOCAB_SOURCE),*(str(build/lib) for lib in LIBRARIES),"-framework","Accelerate",
                        "-lm","-framework","Foundation","-framework","Metal","-framework","MetalKit","-o",exe],check=True)
        def run(mode, data):
            return subprocess.run([exe,str(model),mode],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
        ids = list(map(int,run("tokenize",prompt.encode()).splitlines()))
        decoded = run("detokenize",("\n".join(map(str,output_ids))+"\n").encode())
    return ids, decoded


def prove(rendered, request, reply, tools, server, log, tokenize=tokenize_and_decode):
    read = operator.collect.read
    pinned = read(operator.collect.PROTOCOL)
    launch = read(server/"launch.json")["command"]
    require(launch == pinned["command"] and "--no-context-shift" in launch, "unexpected launch or shifting")
    props = read(server/"props.json")
    require(props["default_generation_settings"]["n_ctx"]==CTX and props["total_slots"]==1
            and props["model_path"]==pinned["assets"]["model_path"], "context, model or slots")
    require(isinstance(rendered,str) and rendered==request["prompt"]==reply["prompt"], "render/request/response mismatch")
    require(request == dict(**qwen.SETTINGS,prompt=rendered,n_predict=qwen.CAP,preserved_tokens=list(qwen.TAGS),
                            grammar=qwen.grammar(tools,"constrained"),grammar_lazy=False), "request drift")
    require(reply["truncated"] is True and reply["stop"] is True and reply["stop_type"]=="limit"
            and reply["model"]==qwen.MODEL and reply["id_slot"]==0 and reply["stopping_word"]=="", "stop evidence")
    settings = reply["generation_settings"]
    # Reuse every original response field check except the now separately proved
    # truncation bit. The original bytes are never modified or re-emitted.
    qwen.completed(dict(reply,truncated=False),rendered,qwen.CAP)
    require(settings["grammar"]==request["grammar"] and settings["grammar_lazy"] is False
            and set(settings["preserved_tokens"])==set(qwen.IDS), "grammar binding")
    generated = reply["tokens"]
    raw = reply["content"]
    require(raw.startswith(qwen.TAGS[0]) and raw[len(qwen.TAGS[0]):].strip()
            and all(t not in raw[len(qwen.TAGS[0]):] for t in qwen.RESERVED)
            and [n for n in generated if n in qwen.IDS]==[qwen.IDS[0]]
            and generated[0]==qwen.IDS[0] and qwen.EOS not in generated, "ambiguous native channel or candidate action")
    used, decoded = tokenize(Path(pinned["assets"]["model_path"]),Path(launch[0]).parents[1],rendered,generated)
    require(decoded == raw.encode(), "generated IDs do not decode to raw text")
    n_in = len(used); n_out = len(generated)
    tm = reply["timings"]
    require(n_in==reply["tokens_evaluated"]==tm["prompt_n"] and tm["cache_n"]==0 and 0<n_in<CTX
            and 0<n_out<qwen.CAP and n_in+n_out==CTX and reply["tokens_cached"]==CTX-1, "input accounting and capacity")
    prefix = STAMP+rb"D slot process_toke: id\s+0 \| task (\d+) \| "
    event = re.findall(prefix+rb"stopped due to running out of context capacity, prompt.n_tokens\(\) = (\d+), task.n_tokens = (\d+), n_gen = (\d+), n_ctx = (\d+)\r?$",log,re.M)
    require(len(event)==1 and tuple(map(int,event[0][1:]))==(CTX-1,n_in,n_out,CTX), "capacity witness")
    task = event[0][0]
    require(not re.search(STAMP+rb"\w slot .*?\| slot context shift,",log,re.M), "context shift")
    inputs = re.findall(STAMP+rb"I slot\s+operator\(\): id\s+0 \| task "+task+rb" \| new prompt, n_ctx_slot = (\d+), n_keep = (\d+), task.n_tokens = (\d+)\r?$",log,re.M)
    require(len(inputs)==1 and tuple(map(int,inputs[0]))==(CTX,0,n_in), "server prompt evaluation count")
    emitted = re.findall(prefix+rb"n_gen = (\d+), n_remaining = \d+, next token: *(-?\d+)",log,re.M)
    require([(int(i),int(t)) for identity,i,t in emitted if identity==task]==list(enumerate(generated,1)),
            "server generation differs from returned token list")
    def token_digest(tokens):
        return sha256(struct.pack("<"+"i"*len(tokens),*tokens)).hexdigest()
    return dict(cause=ERROR,server_task_id=int(task),context=CTX,input_tokens=n_in,generated_tokens=n_out,
                prompt_sha256=sha256(rendered.encode()).hexdigest(),input_i32le_sha256=token_digest(used),
                generated_i32le_sha256=token_digest(generated),generated_utf8_sha256=sha256(decoded).hexdigest())


class CapacityTerminal(Exception):
    def __init__(self, reply):
        self.reply = reply


def respond(method, messages, tools, generate):
    if method != "constrained":
        raise RuntimeError("capacity recording is scoped to constrained Qwen only")
    rendered = None
    def observe(path, request):
        nonlocal rendered
        server = generate.ep.parents[1]/"server"
        log_path = server/"server.log"
        start = log_path.stat().st_size if path == "/completion" else None
        response = generate(path,request)
        if path == "/apply-template":
            rendered = response.get("prompt")
        elif path == "/completion" and response.get("truncated") is True:
            with log_path.open("rb") as stream:
                stream.seek(start)
                witness = stream.read()
            proof = prove(rendered,request,response,tools,server,witness)
            proof.update(log_start_byte=start,log_end_byte=start+len(witness),log_sha256=sha256(witness).hexdigest())
            operator.collect.save(generate.ep/f"capacity-proof-{generate.cycle:03d}.json",proof)
            raise CapacityTerminal(response)
        return response
    try:
        return ORIGINAL_RESPOND(method,messages,tools,observe)
    except CapacityTerminal as exc:
        reply=exc.reply
        return dict(reasoning=reply["content"][len(qwen.TAGS[0]):],calls=[],final=None,error=ERROR,
                    tokens_by_stage=[len(reply["tokens"])])
