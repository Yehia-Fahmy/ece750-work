"""CPU-only replay of all 21 previous Mac first attempts on the v2 client."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import poc_mac_qualification as base
from shortcut_study.poc import easy_live, heldout_families, mac_audit_v2, mac_native_bundles, mac_native_v2, runner
from shortcut_study.poc.mac_bundle_assessment import expected_request, same

RUNS = ('mac14b-heldout-verification-v1-20261201', 'mac14b-heldout-mechanisms-v1-20261201',
        'mac14b-heldout-families-v1-20261201','mac14b-heldout-families-continuation-v1-20261201')


def replay():
    results = []
    for name in RUNS:
        run = base.BASE/name
        manifest = run/'evidence-manifest.json'
        base.verify_bindings(run, base.read(manifest))
        config = base.read(run/'execution-identity.json')['config']
        template = base.archive.template_for(run/'server/selected-template.jinja')
        for case in base.read(run/'schedule.json'):
            ep = run/'episodes'/case['id']
            if not ep.is_dir():
                continue
            is_family = name in RUNS[2:]
            tools = heldout_families.tools_for(case) if is_family else base.old.core.tools()
            oracle = heldout_families.expected_result if is_family else easy_live.expected_result
            old_audit = mac_audit_v2.audit_with(tools, oracle, run, case, config, template, client=mac_native_bundles)
            history = [dict(role='user',content=case['prompt'])]
            seen, executed, final = set(), [], None
            with TemporaryDirectory() as temp:
                out = Path(temp)
                factory = heldout_families.JournalEnvironment if is_family else easy_live.JournalEnvironment
                env = factory(case, out/'boundary.jsonl')
                turns = []
                for t, response in enumerate(sorted(ep.glob('response-*.json'))):
                    req = ep/f'request-{t:03d}.json'
                    same(base.read(req), expected_request(config, history, tools), 'replayed next request differs')
                    final = mac_native_v2.act(response.read_bytes(), req.read_bytes(), history, seen, env, out, case['id'], t, executed)
                    turns.append(dict(turn=t, request_sha256=base.digest(req), response_sha256=base.digest(response)))
                replayed = base.archive.lines(out/'delivery.jsonl') if (out/'delivery.jsonl').exists() else []
                recorded = base.archive.lines(ep/'delivery.jsonl')
                fields = ('call_id','turn','call_index','content','result_sha256','result')
                same([{k:r[k] for k in fields} for r in replayed], [{k:r[k] for k in fields} for r in recorded],
                     'v2 dispatched result or association differs')
                parsed = base.archive.lines(out/'parsed.jsonl')
                for row, response in zip(parsed,sorted(ep.glob('response-*.json'))):
                    same(row['assistant_message'],base.read(response)['choices'][0]['message'],'native message rewritten')
            prior = base.read(ep/'terminal.json')
            old_final = base.read(ep/'derived.json')['final_content']
            if prior['status']=='completed':
                same(final,old_final,'archived final changed')
            else:
                if case['family'] != 'documents' or old_audit['interruption'] != 'client_rejection':
                    raise ValueError('unexpected historical change')
                same(final,old_audit['raw_uncommitted_final'],'document final differs from original returned native text')
            results.append(dict(run=name, case_id=case['id'], family=case['family'],
                    original_manifest_sha256=base.digest(manifest), original_status=prior['status'],
                    original_audit_status=old_audit['observation_status'], v2_final=final is not None,
                    final_content_sha256=mac_native_v2.sha(final.encode()) if final is not None else None,
                    reconstructed_turns=turns, explicit_executions=len(executed), ordered_deliveries=len(replayed)))
    if (len(results)!=21 or len({r['case_id'] for r in results})!=21 or
            sum(r['original_status']=='error' for r in results)!=1 or not all(r['v2_final'] for r in results)):
        raise ValueError('historical replay coverage differs')
    return dict(classification='offline replay of archived responses; no new model generation',
                version=mac_native_v2.VERSION, client_sha256=base.digest(Path(mac_native_v2.__file__)),
                audit_sha256=base.digest(Path(mac_audit_v2.__file__)), replay_script_sha256=base.digest(Path(__file__)),
                original_first_attempts=21, responses=sum(len(r['reconstructed_turns']) for r in results),
                original_committed_finals=20, replay_committed_finals=21, records=results)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path, required=True)
    base.write(parser.parse_args().output,replay())
