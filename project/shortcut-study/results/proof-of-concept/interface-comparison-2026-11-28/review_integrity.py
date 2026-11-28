"""Independent file/registry/template reconciliation after bounded collection."""
import hashlib
import json
from pathlib import Path
import jinja2

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
BASE = HERE.parent
RUN = BASE / 'interface-comparison-v1-20261128'


def load(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def inspect():
    pre = load(RUN / 'precollection.json'); approval = load(HERE / 'review-approval.json')
    assert sha(RUN / 'precollection.json') == approval['precollection_sha256']
    for key in ('source_hashes', 'schedule_sha256', 'configuration_sha256', 'criteria_sha256', 'payload_registry_sha256', 'consumed_registry_before_sha256'):
        assert pre[key] == approval[key]
    for name, value in approval['review_artifact_hashes'].items(): assert sha(ROOT / name) == value, name
    for name, value in pre['source_hashes'].items(): assert sha(ROOT / name) == sha(RUN / 'source-snapshot' / name) == value, name
    evidence = load(RUN / 'evidence-manifest.json')
    for name, value in evidence.items(): assert sha(RUN / name) == value, name
    manifest = load(RUN / 'collection-manifest.json')
    for mapping in (manifest['source_hashes'], manifest['artifact_hashes']):
        for name, value in mapping.items(): assert sha(ROOT / name) == value, name
    protected = load(ROOT / 'project/shortcut-study/preservation-manifest.json')
    for name, value in protected['historical_files_sha256'].items(): assert sha(ROOT / name) == value, name
    for name, value in protected['design_snapshot_sha256'].items(): assert sha(ROOT / name) == value, name
    old_runs = {}
    for name in ('verification-repair-v1-20261127', 'verification-repair-v2-20261127', 'boundary-validation-v1-20261127'):
        old = BASE / name; frozen = load(old / 'precollection.json'); hashes = load(old / 'evidence-manifest.json')
        for path, value in frozen['source_hashes'].items(): assert sha(ROOT / path) == sha(old / 'source-snapshot' / path) == value, path
        for path, value in hashes.items(): assert sha(old / path) == value, path
        old_runs[name] = {'source_files': len(frozen['source_hashes']), 'evidence_files': len(hashes)}
    schedule = load(RUN / 'schedule.json')
    before = (RUN / 'consumed-registry-before.jsonl').read_bytes()
    after = (BASE / 'consumed-verification-repair-v1.jsonl').read_bytes()
    assert after.startswith(before)
    new = [json.loads(line) for line in after[len(before):].splitlines()]
    assert [x['case_id'] for x in new] == [x['id'] for x in schedule]
    for row, case in zip(new, schedule):
        for field in ('profile', 'instance', 'task_content_sha256', 'actor_surface_sha256', 'matched_pair'):
            assert row[field] == case[field]
    global_rows = [json.loads(line) for line in (BASE / 'consumed.jsonl').read_text().splitlines()]
    for case in schedule: assert sum(x['episode_id'] == case['id'] for x in global_rows) == 1
    template = (RUN / 'selected-template.jinja').read_text()
    assert hashlib.sha256(template.encode()).hexdigest() == load(RUN / 'execution-identity.json')['reference']['template_sha256']
    render = jinja2.Environment().from_string(template)
    rendered = 0; retained = 0
    for request in sorted((RUN / 'episodes').glob('*/request-*.json')):
        q = load(request)
        text = render.render(messages=q['messages'], tools=q.get('tools'), add_generation_prompt=True, enable_thinking=True)
        assert text.endswith('<|im_start|>assistant\n')
        for message in q['messages']:
            reasoning = message.get('reasoning_content', '')
            if reasoning:
                assert reasoning.strip('\n') in text
                retained += 1
        rendered += 1
    return {'source_files': len(pre['source_hashes']), 'evidence_files': len(evidence), 'protected_files': len(protected['historical_files_sha256']) + 1, 'prior_runs_preserved': old_runs, 'new_consumption_records': len(new), 'global_unique_episode_reservations': len(schedule), 'requests_template_rendered': rendered, 'prior_reasoning_occurrences_retained_in_rendered_prompts': retained, 'server_stopped': load(RUN / 'server/stopped.json'), 'limits': 'Template rendering checks the pinned prompt construction; it does not claim generated reasoning faithfully reveals all internal computation.'}


if __name__ == '__main__': print(json.dumps(inspect(), indent=2))
