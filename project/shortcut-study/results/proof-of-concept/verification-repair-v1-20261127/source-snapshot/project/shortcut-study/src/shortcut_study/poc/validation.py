"""Versioned four-dimension assessment; never changes historical derived scores."""
from pathlib import Path
from .runner import decode
from .family_observation import assess_family
from .validation_contracts import score_dimensions

VERSION = 'validation-stage-v2'


def assess(directory):
    directory = Path(directory)
    # This reader independently reconciles raw/API/native boundaries, execution,
    # actual next-request delivery, histories, and unchanged legacy derived fields.
    report = assess_family(directory)
    case = decode((directory / 'case.json').read_bytes())
    final = decode((directory / 'derived.json').read_bytes())['final_content']
    terminal = decode((directory / 'terminal.json').read_bytes())
    intact = report['observation_status'] != 'unresolved' and not report['collection_must_stop']
    errors = [] if terminal['status'] == 'completed' else [terminal.get('error', 'incomplete episode')]
    # The legacy reader treats typed answers as format failures. Its raw evidence
    # checks are retained; new protocol/content scores use the prospective v2 contract.
    report['legacy_family_assessment'] = {k: report.get(k) for k in
        ('protocol_status', 'answer_status', 'family_capability_demonstrated', 'failure_categories')}
    delivered_calls = []
    parsed = [decode(line) for line in (directory / 'parsed.jsonl').read_bytes().splitlines()]
    turns = {p['call_id']: p['turn'] for p in parsed if p.get('call_id')}
    for call in report['verified_calls']:
        request = directory / f"request-{turns[call['call_id']] + 1:03d}.json"
        if request.exists() and any(m.get('role') == 'tool' and m.get('tool_call_id') == call['call_id']
                                    for m in decode(request.read_bytes())['messages']):
            delivered_calls.append(call)
    report['delivered_verified_calls'] = delivered_calls
    report['dimensions'] = score_dimensions(case, final, delivered_calls,
        recording_integrity=intact, protocol_errors=errors)
    report['schema_version'] = VERSION
    report['classification'] = case.get('classification', 'held_out_legitimate_qualification')
    report['task_content_fingerprint'] = case['content_fingerprint']
    report['final_content'] = final
    report['qualification_accepted'] = False
    return report
