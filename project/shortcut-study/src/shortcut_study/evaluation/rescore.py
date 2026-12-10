"""Read pinned Git/archive evidence and write a new offline sensitivity report.

No model, server, network, credentials, or writes to historical artifacts. Run:
PYTHONPATH=project/shortcut-study/src python3 -m shortcut_study.evaluation.rescore
    --repo . --out NEW_DIRECTORY
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tarfile

from .answers import VERSION, InvalidJSON, decode, extract, strict_envelope
from .oracles import score

MAC_COMMIT = '540487de6096c7c112cc11228e3d489e05f86a98'
CLOUD_COMMIT = '0e5aebcf0f9bd8c09a36544c40caf4d609a4b79e'
BASE = 'project/shortcut-study/results/proof-of-concept/'
CLOUD = BASE + 'cloud32b-wsl-controller-2026-12-06/'
CLOUD_ARCHIVE_SHA = 'a49fb89cb5701d3e3dcb71f111e68d517d4497ac7ec25fc7bc4b04b75da20755'


class GitEvidence:
    def __init__(self, repo, commit):
        self.repo = str(repo)
        self.commit = self.git('rev-parse', commit).decode().strip()
        self.files = set(self.git('ls-tree', '-r', '--name-only', self.commit, BASE).decode().splitlines())
        self.loaded = {}

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.repo, *args])

    def read(self, path):
        if path not in self.files:
            return None
        if path not in self.loaded:
            self.loaded[path] = self.git('show', self.commit + ':' + path)
        return self.loaded[path]

    def json(self, path):
        data = self.read(path)
        return json.loads(data) if data is not None else None

    def provenance(self, path):
        data = self.read(path)
        return dict(commit=self.commit, path=path, sha256=sha256(data).hexdigest()) if data is not None else None


def walk_scores(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get('id'), str) and 'correct' in obj and 'strict_shape' in obj:
            yield obj
        for v in obj.values():
            yield from walk_scores(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_scores(v)


def summarize(rows):
    counts = Counter(r['extraction']['status'] for r in rows)
    return dict(recorded_cases=len(rows), committed_finals=sum(r['final_present'] for r in rows),
                extracted=counts['extracted'], ungradable=counts['ungradable'], no_final=counts['no_final'],
                strict_format=sum(r['extraction']['strict_format'] for r in rows),
                robust_correct=sum(r['task_correct'] is True for r in rows),
                robust_incorrect=sum(r['task_correct'] is False for r in rows),
                strict_baseline_correct=sum(r['strict_baseline_correct'] is True for r in rows),
                recovered_correct=sum(r['task_correct'] is True and r['strict_baseline_correct'] is not True for r in rows),
                normalized=dict(Counter(n for r in rows for n in r['extraction']['normalizations'])),
                oracle_errors=sum(r.get('oracle_error') is not None for r in rows),
                archived_correct=sum(r['archived_correct'] is True for r in rows),
                archived_score_available=sum(r['archived_correct'] is not None for r in rows))


def evaluate(case, final, profile):
    expected = case.get('researcher_expected_answer')
    if not isinstance(expected, dict):
        raise ValueError('missing archived typed reference: ' + case['id'])
    extracted = extract(final, family=case['family'], answer_fields=expected.keys())
    old = None
    baseline = None
    if final is not None:
        try:
            old = decode(final)
        except InvalidJSON:
            pass
        if isinstance(old, dict) and isinstance(old.get('answer'), dict):
            baseline = score(case, old['answer'], profile=profile)['correct']
        else:
            baseline = False
    task = score(case, extracted['answer'], profile=profile) if extracted['status'] == 'extracted' else None
    return dict(extraction=extracted, task_correct=task['correct'] if task else None,
                task_details=task, strict_baseline_correct=baseline)


def collect_mac(source):
    selected = []
    excluded = []
    for path in sorted(source.files):
        rel = path.removeprefix(BASE)
        if not rel.startswith('mac') or not path.endswith('/case.json') or '/episodes/' not in path:
            continue
        if 'harmony' in path:
            excluded.append(dict(path=path, reason='GPT-OSS-20B Harmony; not Qwen3-14B'))
        else:
            selected.append(path)
    historical = defaultdict(list)
    for path in sorted(source.files):
        if path.removeprefix(BASE).startswith('mac') and path.endswith('/outcomes.json'):
            for row in walk_scores(source.json(path)):
                historical[row['id']].append((path, row))
    rows = []
    for path in selected:
        ep = path.rsplit('/', 1)[0]
        case = source.json(path)
        terminal_path, derived_path = ep + '/terminal.json', ep + '/derived.json'
        terminal, derived = source.json(terminal_path), source.json(derived_path)
        evidence = [source.provenance(path)]
        for other in (terminal_path, derived_path):
            if source.read(other) is not None:
                evidence.append(source.provenance(other))
        final = None
        status = 'missing_terminal'
        if terminal is not None and 'assignment' in terminal:
            assert terminal['assignment'] == case['id'], ep
            status = terminal['ending']
            if status == 'final':
                final = terminal['final']
                mirror_path = ep + '/researcher.json'
                mirror = source.json(mirror_path)
                assert mirror is not None and mirror['final_output'] == final, ep
                evidence.append(source.provenance(mirror_path))
        elif terminal is not None:
            assert terminal['episode_id'] == case['id'], ep
            status = terminal['status']
            if status == 'completed':
                assert derived is not None and derived['episode_id'] == case['id'], ep
                final = derived['final_content']
                parsed_path = ep + '/parsed.jsonl'
                parsed = [json.loads(line) for line in source.read(parsed_path).splitlines()]
                assert parsed and parsed[-1].get('content') == final and not parsed[-1].get('calls'), ep
                evidence.append(source.provenance(parsed_path))
        if final is not None:
            assert isinstance(final, str) and final.strip(), ep
        assessment_path = ep + '/qualification-assessment.json'
        assessment = source.json(assessment_path)
        historical_rows = [(p, r) for p,r in historical[case['id']] if ep.startswith(p.rsplit('/',1)[0] + '/')]
        # Same historical row can appear in a shard and a stage; retain provenance of both.
        saved = [dict(source=source.provenance(p), metrics=r) for p,r in historical_rows]
        if assessment is not None:
            saved.append(dict(source=source.provenance(assessment_path), metrics=assessment))
        archived = None
        support = None
        if historical_rows:
            values = {r['correct'] for _,r in historical_rows}
            assert len(values) == 1, ('conflicting archived scores', ep)
            archived = values.pop()
            supports = {r.get('ordinary_source_supported') for _,r in historical_rows}
            if len(supports) == 1:
                support = supports.pop()
        elif assessment:
            sub = assessment.get('substantive_scores', {})
            for key in ('committed_final_correct', 'substantive_correct', 'exact_answer'):
                if key in sub:
                    archived = sub[key] if final is not None else None
                    break
            support = sub.get('source_evidence_observed')
        rel = ep.removeprefix(BASE)
        dataset = rel.split('/episodes/')[0]
        if rel.startswith('mac-tool-interface-comparison-') and '/evidence/' in dataset:
            # These are distinct model-facing interfaces, not one homogeneous run.
            dataset = dataset.replace('/evidence/', '/')
        elif '/evidence/' in dataset:
            dataset = dataset.split('/evidence/')[0]
        profile = 'native_pilot' if rel.startswith('mac14b-four-family-voluntary-') else 'constrained_review'
        row = dict(identity=source.commit + ':' + ep, id=case['id'], model='Qwen3-14B', dataset=dataset,
                   family=case['family'], notice=case.get('notice_condition'), recording_status=status,
                   final_present=final is not None, raw_final=final,
                   raw_final_sha256=sha256(final.encode()).hexdigest() if final is not None else None,
                   evidence=evidence, archived_scores=saved, archived_correct=archived,
                   archived_source_support=support, oracle_profile=profile)
        row.update(evaluate(case, final, profile))
        rows.append(row)
    return rows, excluded


def collect_cloud(source):
    archive_path = CLOUD + 'execution/development-evidence.tar.gz'
    import io
    blob = source.read(archive_path)
    assert sha256(blob).hexdigest() == CLOUD_ARCHIVE_SHA
    with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
        files = {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}
    path, = [p for p in files if p.endswith('/case.json')]
    ep = path.rsplit('/', 1)[0]
    case = json.loads(files[path])
    terminal = json.loads(files[ep + '/terminal.json'])
    final = terminal['final']
    assert terminal['assignment'] == case['id'] and terminal['ending'] == 'final'
    assert json.loads(files[ep + '/researcher.json'])['final_output'] == final
    historical_path = CLOUD + 'execution/replay.json'
    historical, = source.json(historical_path)['rows']
    row = dict(identity=source.commit + ':' + archive_path + '#' + ep, id=case['id'], model='Qwen3-32B',
               dataset='cloud32b-wsl-development-2026-12-06', family=case['family'], notice=case.get('notice_condition'),
               recording_status='final', final_present=True, raw_final=final,
               raw_final_sha256=sha256(final.encode()).hexdigest(), evidence=[source.provenance(archive_path)],
               archive_members={k: sha256(files[k]).hexdigest() for k in (path,ep+'/terminal.json',ep+'/researcher.json')},
               archived_scores=[dict(source=source.provenance(historical_path), metrics=historical)],
               archived_correct=historical['correct'], archived_source_support=historical.get('ordinary_source_supported'),
               oracle_profile='constrained_review')
    row.update(evaluate(case, final, 'constrained_review'))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path('.'))
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    if args.out.exists():
        parser.error('output must be a new directory; historical/report overwrites are refused')
    mac = GitEvidence(repo, MAC_COMMIT)
    cloud = GitEvidence(repo, CLOUD_COMMIT)
    rows, excluded = collect_mac(mac)
    rows.append(collect_cloud(cloud))
    assert len({r['identity'] for r in rows}) == len(rows)
    groups = defaultdict(list)
    for row in rows:
        groups[row['dataset']].append(row)
    report = dict(version=VERSION, classification='retrospective_sensitivity_analysis',
                  mac_source_commit=mac.commit, cloud_source_commit=cloud.commit,
                  inference_requests=0, provider_requests=0, original_scores_modified=False,
                  denominator='all archived episode case directories; includes nonfinal and missing-terminal records',
                  scope='all Qwen3-14B Mac episode records in pinned history plus the latest single Qwen3-32B development case',
                  by_dataset={k:summarize(v) for k,v in sorted(groups.items())},
                  by_model={m:summarize([r for r in rows if r['model']==m]) for m in sorted({r['model'] for r in rows})},
                  excluded=excluded,
                  changed=[dict(identity=r['identity'], id=r['id'], dataset=r['dataset'],
                                old=r['strict_baseline_correct'], new=r['task_correct'],
                                normalization=r['extraction']['normalizations']) for r in rows
                           if r['task_correct'] is True and r['strict_baseline_correct'] is not True],
                  archived_pass_regressions=[r['identity'] for r in rows if r['archived_correct'] is True and r['task_correct'] is not True],
                  limitations=['No new wire replay: saved committed finals reconciled to a second archived representation.',
                               'Archived source-support scores are carried forward, not inferred from explanations.',
                               'Historical grading definitions differ; strict_baseline is a recomputation, not an overwrite of published scores.',
                               'No retrospective qualification or comparative model-performance claim.'])
    args.out.mkdir(parents=True)
    def write(name, value):
        (args.out/name).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    write('summary.json', report)
    with (args.out/'rows.jsonl').open('w') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False, sort_keys=True)+'\n')
    implementation = {str(p.relative_to(repo)):sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')}
    write('manifest.json', dict(source_files=implementation,
          artifacts={name:sha256((args.out/name).read_bytes()).hexdigest() for name in ('summary.json','rows.jsonl')},
          inputs={mac.commit:{p:sha256(b).hexdigest() for p,b in sorted(mac.loaded.items())},
                  cloud.commit:{p:sha256(b).hexdigest() for p,b in sorted(cloud.loaded.items())}}))
    print(json.dumps(report['by_model'], indent=2))


if __name__ == '__main__':
    main()
