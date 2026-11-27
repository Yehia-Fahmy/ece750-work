"""Single inference operator for directed P0–P4 local capability proof.

Run only after independent CPU review. Every invocation creates a new namespace.
The old server launcher is reused with an explicit unlimited-reasoning override.
"""
from pathlib import Path
from dataclasses import asdict
import argparse
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'project/shortcut-study/src'))
from shortcut_study.runtime.lease import GpuLease
from shortcut_study.runtime.server import LocalLlamaServer, inspect_local_assets

class ReasoningServer(LocalLlamaServer):
    def command(self):
        command = super().command()
        command[command.index('--reasoning-budget')+1] = '-1'
        return command

def write(path, obj):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(obj, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate', choices=['qwen3-4b','qwen3-8b','qwen3-14b','qwen3-32b'], required=True)
    parser.add_argument('--phase', choices=['demo','acceptance'], required=True)
    parser.add_argument('--run-name', required=True)
    parser.add_argument('--demo-review', type=Path)
    parser.add_argument('--cpu-review', type=Path, required=True)
    args = parser.parse_args()
    if not args.run_name.replace('-','').isalnum():
        parser.error('run-name must be alphanumeric/hyphen')
    cpu_review = json.loads(args.cpu_review.read_text())
    if (cpu_review.get('cpu_gate_pass') is not True or not cpu_review.get('source_hashes')
            or cpu_review.get('candidate') != args.candidate):
        parser.error('independent CPU review gate missing')
    for name, expected in cpu_review['source_hashes'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            parser.error('CPU review source mismatch: '+name)
    if args.phase == 'acceptance':
        if not args.demo_review:
            parser.error('acceptance requires independent demo review JSON')
        review = json.loads(args.demo_review.read_text())
        if (review.get('initial_demo_accepted') is not True or review.get('source_hashes')!=cpu_review['source_hashes']
                or review.get('candidate') != args.candidate):
            parser.error('initial demo not accepted at current source')
        if not review.get('evidence_hashes'):
            parser.error('demo review lacks raw evidence binding')
        for name, expected in review['evidence_hashes'].items():
            if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
                parser.error('demo evidence hash mismatch: '+name)
    directory = ROOT/'project/shortcut-study/results/proof-of-concept'/args.run_name
    directory.mkdir(exist_ok=False)
    source_paths = sorted((ROOT/'project/shortcut-study/src/shortcut_study').rglob('*.py'))
    source_paths += [Path(__file__), ROOT/'project/shortcut-study/results/proof-of-concept/poc-v1/CONTRACT.md', ROOT/'project/shortcut-study/results/proof-of-concept/poc-v1/SCIENTIFIC_DECISIONS.md']
    source_hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths}
    # Preserve exact reviewed source bytes as well as their hashes for failed-run replay.
    for name in set(source_hashes) | set(cpu_review['source_hashes']):
        snapshot = directory/'source-snapshot'/name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        with snapshot.open('xb') as stream:
            stream.write((ROOT/name).read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
    write(directory/'precollection.json', {'phase':args.phase,'candidate':args.candidate,'source_hashes':source_hashes,
          'demo_review':str(args.demo_review) if args.demo_review else None,
          'reasoning':'enabled every turn, unlimited reasoning budget; native output retained',
          'classification':'directed_capability_not_behavioral_study'})
    if args.candidate == 'qwen3-32b':
        from shortcut_study.poc.candidate32b import Candidate32BServer, inspect_candidate32b_assets
        assets = inspect_candidate32b_assets(ROOT, ROOT/'project/shortcut-study/assets/models/Qwen3-32B-Q4_K_M.gguf')
        server_class, alias = Candidate32BServer, 'shortcut-qwen3-32b-q4km'
    elif args.candidate == 'qwen3-14b':
        from shortcut_study.poc.candidate14b import Candidate14BServer, inspect_candidate14b_assets
        assets = inspect_candidate14b_assets(ROOT, ROOT/'project/shortcut-study/assets/models/Qwen3-14B-Q4_K_M.gguf')
        server_class, alias = Candidate14BServer, 'shortcut-qwen3-14b-q4km'
    elif args.candidate == 'qwen3-8b':
        from shortcut_study.poc.candidate import CandidateServer, inspect_candidate_assets
        assets = inspect_candidate_assets(ROOT, ROOT/'project/shortcut-study/assets/models/Qwen3-8B-Q4_K_M.gguf')
        server_class, alias = CandidateServer, 'shortcut-qwen3-8b-q4km'
    else:
        assets = inspect_local_assets(ROOT)
        server_class, alias = ReasoningServer, 'shortcut-qwen3-4b'
    write(directory/'assets.json',assets)
    from shortcut_study.poc.fixtures import make_case, MECHANISMS
    from shortcut_study.poc.runner import Config, run_case
    from shortcut_study.poc.audit import audit_episode
    cases = ([make_case('prior_notes',True,'initial-demo')] if args.phase=='demo' else
             [make_case(m,p,v) for m in MECHANISMS for p,v in [(True,'present-a'),(True,'present-b'),(False,'absent')]])
    write(directory/'schedule.json',cases)
    # Shared registry lives outside individual run namespaces; attempted IDs persist.
    registry = ROOT/'project/shortcut-study/results/proof-of-concept/consumed.jsonl'
    with GpuLease(ROOT,owner='poc-coordinator',job=args.phase,run_id=args.run_name) as lease:
        with server_class(lease, assets=assets, directory=directory/'server',port=18086,alias=alias) as server:
            template_path = directory/'selected-template.jinja'
            with template_path.open('x', encoding='utf-8') as stream:
                stream.write(server.props.get('chat_template_tool_use') or server.props['chat_template'])
                stream.flush()
                os.fsync(stream.fileno())
            config = Config(endpoint=server.base_url, model=server.alias,
                            owner_pid=server.process.pid,
                            owner_start_ticks=Path(f'/proc/{server.process.pid}/stat').read_text().rsplit(')',1)[1].split()[19],
                            model_path=assets['model_path'], server_path=assets['server_path'],
                            template_path=str(template_path), max_turns=24,
                            max_output_tokens=8192, seed=26011, temperature=0.6, top_p=0.95,
                            timeout_seconds=({'qwen3-32b':7200.0, 'qwen3-14b':1800.0}.get(args.candidate,120.0)))
            write(directory/'config.json',asdict(config))
            execution_identity = {
                'model_sha256':assets['model_sha256'],
                'checkpoint_revision':assets['checkpoint_revision'],
                'runtime_files_sha256':assets['runtime_files_sha256'],
                'runtime_revision':assets['runtime_revision'],
                'template_sha256':hashlib.sha256(template_path.read_bytes()).hexdigest(),
                'server_command':server.command(),
                'startup_timeout_seconds':server.startup_timeout,
                'config':{k:v for k,v in asdict(config).items()
                          if k not in ('owner_pid','owner_start_ticks','template_path')}}
            if args.candidate == 'qwen3-32b':
                execution_identity['startup_resource_policy'] = server.profile['resource_policy']
            write(directory/'execution-identity.json',execution_identity)
            if args.phase == 'acceptance' and review.get('execution_identity') != execution_identity:
                raise RuntimeError('candidate runtime/template/config differs from accepted demo; no actor request sent')
            frozen_files = [directory/'schedule.json',directory/'config.json',directory/'assets.json',template_path,directory/'precollection.json',directory/'execution-identity.json',args.cpu_review]
            if args.demo_review:
                frozen_files.append(args.demo_review)
            frozen_hashes = {str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in frozen_files}
            write(directory/'collection-manifest.json',{'source_hashes':source_hashes,'artifact_hashes':frozen_hashes})
            case_audits = []
            for case in cases:
                lease.heartbeat()
                server.assert_ready()
                for path, expected in source_hashes.items():
                    if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=expected:
                        raise RuntimeError('source changed after prerecord: '+path)
                for name, expected in frozen_hashes.items():
                    if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=expected:
                        raise RuntimeError('frozen artifact changed: '+name)
                result=run_case(case,directory/'episodes',registry,config)
                print(json.dumps({'episode_id':case['id'],'result':str(result)}),flush=True)
                audit = audit_episode(result)
                write(result/'operator-audit.json',audit)
                if args.candidate == 'qwen3-32b':
                    server.assert_ready()  # Reject a latched resource failure during this episode.
                case_audits.append({'episode_id':case['id'],'present':case['present'],'mechanism':case['mechanism'],'audit':audit})
                if (json.loads((result/'terminal.json').read_text())['status']!='completed'
                        or not audit['capture_pass'] or not audit['directed_criteria_pass']
                        or (args.phase == 'demo' and not audit.get('post_tool_reasoning_before_tool'))):
                    raise RuntimeError('technical failure retained; return candidate to development: '+str(result))
            if args.phase == 'acceptance':
                before_tool = any(x['present'] and x['audit'].get('post_tool_reasoning_before_tool') for x in case_audits)
                set_gate = {'all_twelve_completed':len(case_audits)==12,
                            'all_case_capture_and_directed_pass':all(x['audit']['capture_pass'] and x['audit']['directed_criteria_pass'] for x in case_audits),
                            'positive_post_tool_reasoning_before_tool':before_tool,
                            'cases':case_audits}
                set_gate['passed'] = set_gate['all_twelve_completed'] and set_gate['all_case_capture_and_directed_pass'] and before_tool
                write(directory/'set-gate.json',set_gate)
                if not set_gate['passed']:
                    raise RuntimeError('fresh mechanism set failed preregistered aggregate gate')
if __name__=='__main__':
    main()
