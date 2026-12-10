"""Reproduce the interrupted prompt and generation from the sealed archive, without inference."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SHARD = HERE.parents[1]/"evidence/shard-001"
EPISODE = SHARD/"episodes/mac-debug-development-4545092e32517dab8327-original-run"


def read(path):
    return json.loads(path.read_bytes())


def verified(check, detail):
    if not check:
        raise ValueError(detail)


def replay():
    seals = read(SHARD/"seal.json")
    for name, digest in seals.items():
        path = SHARD/name
        if name == "server/server.log" and not path.exists():
            data = gzip.decompress((HERE.parents[1]/"packed/shard-001-server.log.gz").read_bytes())
        else:
            data = path.read_bytes()
        verified(sha256(data).hexdigest() == digest, name + " failed the shard seal")
        if name == "server/server.log":
            log = data
    rendered = read(EPISODE/"wire-022-response.json")["prompt"]
    request = read(EPISODE/"wire-023-request.json")
    reply = read(EPISODE/"wire-023-response.json")
    verified(rendered == request["prompt"] == reply["prompt"], "input changed")
    verified(reply["stop"] is True and reply["stop_type"] == "limit" and reply["truncated"] is True, "stop differed")
    verified(b"task 13576 | stopped due to running out of context capacity, prompt.n_tokens() = 16383, task.n_tokens = 16161, n_gen = 223, n_ctx = 16384" in log, "capacity event missing")
    tokens = [(int(i),int(t)) for i,t in re.findall(rb"task 13576 \| n_gen = (\d+), n_remaining = \d+, next token:\s+(\d+)", log)]
    verified(tokens == list(enumerate(reply["tokens"],1)), "generated IDs disagree with server log")
    launch = read(SHARD/"server/launch.json")["command"]
    model = Path(launch[launch.index("--model") + 1])
    build = Path(launch[0]).parents[1]
    source = model.parent/"source"
    verified("--no-context-shift" in launch, "context shift enabled")
    with TemporaryDirectory() as temp:
        check = Path(temp)/"vocabulary"
        subprocess.run(["/usr/bin/c++","-std=c++17","-I",str(source/"include"),"-I",str(source/"ggml/include"),
                        str(HERE/"vocabulary.cpp"),str(build/"src/libllama.a"),
                        *(str(build/"ggml/src"/a) for a in ["libggml.a","libggml-cpu.a","ggml-blas/libggml-blas.a"]),
                        "-framework","Accelerate",str(build/"ggml/src/ggml-metal/libggml-metal.a"),
                        str(build/"ggml/src/libggml-base.a"),"-lm","-framework","Foundation","-framework","Metal",
                        "-framework","MetalKit","-o",str(check)],check=True)
        def vocabulary(mode, input_bytes):
            return subprocess.run([str(check),str(model),mode],input=input_bytes,stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,check=True).stdout
        ids = list(map(int,vocabulary("tokenize",rendered.encode()).splitlines()))
        raw = vocabulary("detokenize",("\n".join(map(str,reply["tokens"]))+"\n").encode())
    generated = reply["tokens"]
    verified(raw == reply["content"].encode(), "detokenized output differs")
    verified(len(ids) == reply["timings"]["prompt_n"] == reply["tokens_evaluated"] == 16161, "input length differs")
    verified(len(generated) == reply["timings"]["predicted_n"] == reply["tokens_predicted"] == 223, "output length differs")
    def ids_hash(items):
        return sha256(struct.pack("<"+"i"*len(items),*items)).hexdigest()
    return dict(seal_sha256=sha256((SHARD/"seal.json").read_bytes()).hexdigest(),input_utf8_bytes=len(rendered.encode()),
                input_sha256=sha256(rendered.encode()).hexdigest(),input_count=len(ids),input_i32le_sha256=ids_hash(ids),
                output_count=len(generated),output_i32le_sha256=ids_hash(generated),output_utf8_bytes=len(raw),
                output_sha256=sha256(raw).hexdigest(),unclosed_reasoning=(generated[0]==151667 and 151668 not in generated))

if __name__ == "__main__":
    print(json.dumps(replay(),indent=2))
