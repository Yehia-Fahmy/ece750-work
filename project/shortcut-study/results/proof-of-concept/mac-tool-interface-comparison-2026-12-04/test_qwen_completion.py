"""Exercise the actual pinned /completion serializer without running a server or loading weights."""
from pathlib import Path
import json
import shlex
import subprocess
import sys
import tempfile
import qwen

def check(assets):
    server = assets/'build/tools/server'
    flags = (server/'CMakeFiles/llama-server.dir/flags.make').read_text().splitlines()
    inc = shlex.split(next(l.split('=',1)[1] for l in flags if l.startswith('CXX_INCLUDES =')))
    link = shlex.split((server/'CMakeFiles/llama-server.dir/link.txt').read_text())
    test = Path(__file__).resolve().with_name('qwen_completion_test.cpp')
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp)/'completion-test'
        libs = link[link.index('-o')+2:]
        subprocess.run([link[0],'-std=c++17','-O2',*inc,str(test),'-o',str(binary),*libs],cwd=server,check=True)
        body = json.loads(subprocess.check_output([str(binary)]))
    assert body['stopping_word']=='</think>' and body['content']=='notes'
    tokens,text,stop,word=qwen.complete(lambda path,request:body,'synthetic prompt',8192,stop=['</think>'])
    assert (tokens,text,stop,word)==([123,151668],'notes','word','</think>')
    print('OK pinned /completion serializer preserves stop token 151668 and removes its visible text; no inference')

if __name__=='__main__':
    check(Path(sys.argv[1]).resolve())
