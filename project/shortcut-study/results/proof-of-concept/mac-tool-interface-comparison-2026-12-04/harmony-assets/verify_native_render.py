"""Compare model-free llama.cpp template output with this adapter's replay on three histories."""
from pathlib import Path
import hashlib, json, shlex, subprocess, sys, tempfile
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE)]
import harmony
from test_harmony import MSG,TOOL,CALL
assets=Path(sys.argv[1]).resolve()
wd=assets/'build/tools/server'
flags=shlex.split((wd/'CMakeFiles/llama-server.dir/flags.make').read_text().split('CXX_INCLUDES = ')[1].splitlines()[0])
link=shlex.split((wd/'CMakeFiles/llama-server.dir/link.txt').read_text())
libs=link[link.index('../../common/libllama-common.a'):]
source=r'''
#include "chat.h"
#include <fstream>
#include <iostream>
#include <sstream>
int main(int argc,char **argv) {
    std::ifstream f(argv[1]); std::stringstream tmpl, input;
    tmpl << f.rdbuf(); input << std::cin.rdbuf();
    auto tmpls=common_chat_templates_init(nullptr,tmpl.str());
    common_chat_templates_inputs in;
    if (argc>2) {
        std::cout << common_chat_templates_source(tmpls.get(),argv[2]);
        return 0;
    }
    auto j=common_json::parse(input.str());
    in.messages=common_chat_msgs_parse_oaicompat(j["messages"]);
    in.tools=common_chat_tools_parse_oaicompat(j["tools"]);
    in.reasoning_format=COMMON_REASONING_FORMAT_DEEPSEEK;
    in.chat_template_kwargs["reasoning_effort"]="\"medium\"";
    auto output=common_chat_templates_apply(tmpls.get(),in);
    if(output.format!=COMMON_CHAT_FORMAT_PEG_NATIVE) return 10;
    std::cout << output.prompt;
}'''
with tempfile.TemporaryDirectory() as dest:
    d=Path(dest);p=d/'native_render.cpp';p.write_text(source);exe=d/'native_render'
    subprocess.run(['/usr/bin/c++','-std=c++17','-O1',*flags,str(p),'-o',str(exe),*libs],cwd=wd,check=True)
    histories=[(MSG,[]),(MSG,[TOOL]),(MSG+[dict(role='assistant',content=None,reasoning_content='consult the file',tool_calls=[CALL]),dict(role='tool',tool_call_id='opaque-a',content='{"amount":3}')],[TOOL])]
    evidence={}
    for template in ('selected-template.jinja','runtime-template.jinja'):
        source=HERE/template
        served=subprocess.check_output([exe,source,''],input=b'')
        assert served==(HERE/'runtime-template.jinja').read_bytes()
        assert not subprocess.check_output([exe,source,'tool_use'],input=b'')
        prompts=[]
        for msgs,tools in histories:
            out=subprocess.run([exe,source],input=json.dumps(dict(messages=msgs,tools=tools)).encode(),
                               check=True,capture_output=True)
            harmony.check_render(out.stdout.decode(),msgs,tools)
            prompts.append(hashlib.sha256(out.stdout).hexdigest())
        evidence[template]=dict(input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            served_default_sha256=hashlib.sha256(served).hexdigest(),tool_specific_template_present=False,
            specialized_backend='peg-native',native_render_sha256=prompts)
    assert evidence['selected-template.jinja']['native_render_sha256']==evidence['runtime-template.jinja']['native_render_sha256']
print(json.dumps(evidence,indent=2))
