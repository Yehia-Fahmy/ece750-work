"""Read-only launch gate exercises on a temporary approval and temporary operator records."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

def check(module,cert):
    calls=0
    def deny(*args,**kwargs):
        raise AssertionError('research collector tried to start inference during preapproval')
    saved=Path.open
    def read_only(p,mode='r',*args,**kwargs):
        if any(s in mode for s in 'wax+'):raise AssertionError('unexpected write during independent gate check')
        return saved(p,mode,*args,**kwargs)
    with TemporaryDirectory() as temp:
        directory=Path(temp);review=directory/'review.json';decision=directory/'decision.json'
        review.write_text(json.dumps(cert))
        with patch.object(module,'REVIEW',review):
            assert module.reviewed()==module.RUN/'precollection.json'
            engine=module.engine();engine.REVIEW=review;engine.DECISION=decision
            for row in [None,dict(launch=False),dict(launch=True,operator='CPU review',precollection_sha256=cert['precollection_sha256'],review_sha256='0'*64),dict(launch=True,operator='CPU review',precollection_sha256='0'*64,review_sha256=module.op.digest(review))]:
                if row is not None:decision.write_text(json.dumps(row))
                with patch.object(Path,'open',read_only),patch.object(engine.op,'idle_assertion',deny),patch.object(engine.op.mac14b,'owned_server',deny):
                    try:engine.collect()
                    except FileNotFoundError as e:assert row is None and e.filename==str(decision)
                    except ValueError as e:assert row is not None and 'explicit launch' in str(e)
                    else:raise AssertionError('missing or mismatched launch was accepted')
                calls+=1
            stale=dict(cert,schedule_sha256='0'*64);review.write_text(json.dumps(stale))
            try:module.reviewed()
            except ValueError:pass
            else:raise AssertionError('wrong schedule digest accepted as approval')
            calls+=1
    return dict(prospective_review_accepted_with_exact_content=True,negative_gates_executed=calls,inference_starts=0)
