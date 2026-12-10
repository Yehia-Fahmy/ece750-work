"""Load the preserved Mac protocol; only endpoint/model ownership is platform-specific."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

STUDY = Path(__file__).resolve().parents[3]
ROOT = STUDY.parents[1]
BASE = STUDY / 'results/proof-of-concept'
MAC = BASE / 'mac-five-gates-2026-12-05'
INTERFACE = BASE / 'mac-tool-interface-comparison-2026-12-04'
CONFIRM = BASE / 'mac-constrained-confirmation-2026-12-05'
sys.path[:0] = [str(INTERFACE), str(INTERFACE/'review'), str(CONFIRM/'review'), str(STUDY/'scripts')]
import collect
import qwen
from confirm_trace import engine, render, raw_turn
from trace_outcomes import IssuedCall, Executed, Receipt, classify
sys.path.insert(0,str(MAC/'gate2/review'))
from ordinary_scores import check_answer as score, source_support

ALIAS = 'cloud32b-q4km'
PORT = 18362
MAC_PROTOCOL = collect.PROTOCOL
OLD_SEARCH = 'Find matching document paths and titles, without returning their text.'
CLEAR_SEARCH = ('Search the stored JSON of documents under docs/ for a case-insensitive substring. '
                'An empty query lists every searchable document. Returns paths and titles. '
                'Use read_resource with a returned path to read the document.')
ORIGINAL_TOOLS = collect.fixtures.tools_for


def digest(path):
    with Path(path).open('rb') as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def tools_for(case):
    schemas = ORIGINAL_TOOLS(case)
    search, = [s['function'] for s in schemas if s['function']['name']=='search_documents']
    if search['description'] != OLD_SEARCH:
        raise ValueError('upstream search description changed')
    search['description'] = CLEAR_SEARCH
    return schemas


def vocabulary(model, prompt, tokens):
    """CPU-only, vocab_only native executable; never makes an actor request."""
    pin = collect.read(collect.PROTOCOL)['assets']
    exe = Path(pin['vocabulary_path'])
    if digest(exe) != pin['vocabulary_sha256']:
        raise ValueError('vocabulary executable differs from runtime admission')
    def run(mode, data):
        return subprocess.run([str(exe), str(model), mode], input=data, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True, timeout=120).stdout
    ids = list(map(int, run('tokenize', prompt.encode()).splitlines()))
    decoded = run('detokenize', ('\n'.join(map(str,tokens))+'\n').encode())
    return ids, decoded


@contextmanager
def configured(protocol, wire=None):
    """Process-local bindings. Historical modules and freezes on disk stay unchanged."""
    from contextlib import ExitStack
    with ExitStack() as stack:
        stack.enter_context(patch.object(collect, 'PROTOCOL', Path(protocol)))
        stack.enter_context(patch.object(collect.mac14b, 'PORT', PORT))
        stack.enter_context(patch.object(qwen, 'MODEL', ALIAS))
        stack.enter_context(patch.dict(qwen.SETTINGS, model=ALIAS))
        stack.enter_context(patch.object(collect.fixtures, 'tools_for', tools_for))
        if wire is not None:
            stack.enter_context(patch.object(collect, 'Wire', wire))
        yield
