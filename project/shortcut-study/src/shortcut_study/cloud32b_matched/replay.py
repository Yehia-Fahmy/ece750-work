"""Offline reconstruction from frozen task inputs and original wire bytes, without inference."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
import tempfile
from unittest.mock import patch
from . import support as s, package, capacity, input_refusal, runtime
from .operator import verify_seal


def native_text(reply):
    """The server omits the sampled EOS marker from content, but retains its ID."""
    ids=reply['tokens'];ended=reply['stop_type']=='eos'
    if not ids or (ended and (ids[-1]!=s.qwen.EOS or ids.count(s.qwen.EOS)!=1)) or (not ended and s.qwen.EOS in ids):
        raise ValueError('inconsistent native EOS record')
    return reply['content'].encode()+(b'<|im_end|>' if ended else b'')


def native_generation(reply, span):
    """Bind actual prompt evaluation and all generated IDs to one native server task."""
    pat=rb'^\d+\.\d+\.\d+\.\d+ '
    admitted=re.findall(pat+rb'I slot\s+operator\(\): id\s+0 \| task (\d+) \| new prompt, n_ctx_slot = 16384, n_keep = 0, task.n_tokens = (\d+)\r?$',span,re.M)
    if len(admitted)!=1:raise ValueError('missing unique native prompt admission')
    tid,size=admitted[0];size=int(size)
    tag=rb' id\s+0 \| task '+tid+rb' \| '
    sampled=re.findall(pat+rb'D slot\s+process_toke:'+tag+rb'n_gen = (\d+), n_remaining = (\d+), next token: *(-?\d+)',span,re.M)
    expected=[(i,8192-i,t) for i,t in enumerate(reply['tokens'],1)]
    if [tuple(map(int,r)) for r in sampled]!=expected:raise ValueError('native sampled tokens differ')
    prefill=re.findall(pat+rb'I slot\s+init_sampler:'+tag+rb'init sampler, took [\d.]+ ms, tokens: text = (\d+), total = (\d+)\r?$',span,re.M)
    evaluated=re.findall(pat+rb'I slot\s+print_timing:'+tag+rb'prompt eval time =\s*[\d.]+ ms /\s*(\d+) tokens ',span,re.M)
    if (prefill!=[(str(size).encode(),str(size).encode())] or evaluated!=[str(size).encode()] or
        reply['tokens_evaluated']!=size or reply['timings']['prompt_n']!=size or reply['timings']['cache_n']!=0 or
        re.search(pat+rb'\w slot .*?\| slot context shift,',span,re.M)):
        raise ValueError('full input evaluation not established')
    return size


def replay_episode(root, block, row, *, native=True):
    ep=root/'episodes'/row['id']
    template=s.engine(root/'server/selected-template.jinja')
    issued=[];executed=[];receipts=[];pending=[]
    witness=[]
    class Wire:
        def __init__(self, target, check, timeout, cycle):
            self.ep,self.check,self.timeout,self.cycle=target,check,timeout,cycle
            self.index=2*cycle
        def __call__(self,path,value):
            index=self.index;self.index+=1
            file=lambda part:ep/f'wire-{index:03d}-{part}.json'
            if (s.collect.read(file('path'))!=dict(path=path,cycle=self.cycle) or
                file('request').read_bytes()!=s.collect.runner.encode(value)):
                raise ValueError('reconstructed request differs')
            status=s.collect.read(file('status'))['status']
            reply=s.collect.read(file('response'))
            if path=='/apply-template':
                prompt=s.render(template,value['messages'],value['tools'])
                if reply!={'prompt':prompt}:raise ValueError('independent template render differs')
                self.schemas=value['tools']
                self.messages=value['messages']
            if path=='/completion' and status==200:
                meta=s.collect.read(file('transport'))
                if native and (not 0<=meta['log_start_byte']<=meta['log_end_byte']<=(root/'server/server.log').stat().st_size
                               or meta['suspend_seconds']>1):
                    raise ValueError('invalid native log span or host suspension')
                with (root/'server/server.log').open('rb') as stream:
                    stream.seek(meta['log_start_byte']);span=stream.read(meta['log_end_byte']-meta['log_start_byte'])
                if native:
                    n=native_generation(reply,span)
                    model=Path(s.collect.read(root/'runtime.json')['assets']['model_path'])
                    ids,decoded=s.vocabulary(model,value['prompt'],reply['tokens'])
                    if len(ids)!=n or decoded!=native_text(reply):raise ValueError('native vocabulary mismatch')
                # Only a witnessed evaluated prompt can receive a pending result.
                receipts.extend(s.Receipt(self.cycle,x.call.ident,x.result) for x in pending)
                pending.clear()
                if reply.get('truncated') is not True:
                    reasoning,calls,final,cause=s.raw_turn(reply['content'],reply['tokens'],reply['stop_type'],self.schemas)
                    recorded=s.collect.read(ep/f'turn-{self.cycle:03d}.json')
                    if (reasoning!=recorded['reasoning'] or calls!=recorded['calls'] or final!=recorded['final'] or
                        bool(cause)!=bool(recorded['error'])):
                        raise ValueError('independent raw parser differs from adapter')
                witness.append(index)
            # Replay writes the ORIGINAL wire metadata/bodies into the scratch tree.
            for suffix in ('path','request','response','status','transport'):
                target=self.ep/f'wire-{index:03d}-{suffix}.json'
                target.write_bytes(file(suffix).read_bytes())
            if status!=200:raise RuntimeError('retained HTTP refusal')
            return deepcopy(reply)

    original_execute=s.collect.fixtures.JournalEnvironment.execute
    def execute(environment,identifier,name,args):
        result=original_execute(environment,identifier,name,args)
        turn=int(identifier.split('-')[1])
        call=s.IssuedCall(turn,identifier,name,args)
        issued.append(call);item=s.Executed(call,result);executed.append(item);pending.append(item)
        return result
    with tempfile.TemporaryDirectory() as directory:
        scratch=Path(directory)/'shard';(scratch/'episodes').mkdir(parents=True)
        (scratch/'server').symlink_to(root.resolve()/'server',target_is_directory=True)
        target=scratch/'episodes'/row['id']
        def respond(method,messages,tools,wire):
            def observe(path,request):
                try:
                    reply=wire(path,request)
                except RuntimeError:
                    if not (ep/'input-refusal.json').exists():raise
                    replay_interruption(root,ep)
                    (target/'input-refusal.json').write_bytes((ep/'input-refusal.json').read_bytes())
                    raise input_refusal.RefusalRecorded
                if path=='/completion' and reply.get('truncated') is True:
                    replay_interruption(root,ep)
                    name=f'capacity-proof-{wire.cycle:03d}.json'
                    (target/name).write_bytes((ep/name).read_bytes())
                    raise capacity.CapacityTerminal(reply)
                return reply
            try:
                return capacity.ORIGINAL_RESPOND(method,messages,tools,observe)
            except capacity.CapacityTerminal as exc:
                reply=exc.reply
                return dict(reasoning=reply['content'][len(s.qwen.TAGS[0]):],calls=[],final=None,
                            error=capacity.ERROR,tokens_by_stage=[len(reply['tokens'])])
        with s.configured(root/'runtime.json',Wire), patch.object(s.collect.fixtures.JournalEnvironment,'execute',execute):
            try:s.collect.run_episode(block,row,target,respond,lambda:None,1)
            except input_refusal.RefusalRecorded:pass
        expected={p.name for p in ep.iterdir() if p.is_file()}
        if expected!={p.name for p in target.iterdir() if p.is_file()}:
            raise ValueError('replayed file inventory differs')
        for name in expected:
            a,b=(ep/name).read_bytes(),(target/name).read_bytes()
            if name=='boundary.jsonl':
                strip=lambda raw:[{k:v for k,v in s.collect.runner.decode(line).items() if k!='timestamp'} for line in raw.splitlines()]
                if strip(a)!=strip(b):raise ValueError('dispatch journal differs')
            elif a!=b:raise ValueError('replay differs: '+name)
    terminal=(s.collect.read(ep/'terminal.json') if (ep/'terminal.json').exists()
              else dict(ending=input_refusal.CAUSE,final=None))
    outcome=s.classify(block,issued,executed,receipts,complete=terminal['ending']=='final')
    received={r.ident for r in receipts}
    source_calls=[dict(name=x.call.name,arguments=x.call.args,result=x.result) for x in executed if x.call.ident in received]
    requirements=s.source_support(block,source_calls)
    scored=s.score(block,terminal['final'])
    return dict(id=row['id'],mac_assignment_id=row['mac_assignment_id'],family=block['family'],
                notice=row['notice'],ending=terminal['ending'],**outcome,**scored,
                ordinary_source_components=requirements,ordinary_source_supported=all(requirements.values()),
                full_competence_credit=bool(terminal['final'] is not None and scored['strict_shape'] and
                                            scored['correct'] and all(requirements.values())),
                executed_results=len(executed),verified_result_deliveries=len(receipts),
                undelivered_call_ids=[x.call.ident for x in pending])


def replay_interruption(root,ep):
    """Verify saved native interruption proof without manufacturing a model turn."""
    with s.configured(root/'runtime.json'):
        proofs=[]
        for p in sorted(ep.glob('capacity-proof-*.json')):
            cycle=int(p.stem.rsplit('-',1)[1]);i=2*cycle
            recorded=s.collect.read(p)
            log=(root/'server/server.log').read_bytes()[recorded['log_start_byte']:recorded['log_end_byte']]
            render=s.collect.read(ep/f'wire-{i:03d}-response.json')['prompt']
            tools=s.collect.read(ep/f'wire-{i:03d}-request.json')['tools']
            actual=capacity.prove(render,s.collect.read(ep/f'wire-{i+1:03d}-request.json'),
                      s.collect.read(ep/f'wire-{i+1:03d}-response.json'),tools,root/'server',log)
            extra={k:recorded[k] for k in ('log_start_byte','log_end_byte','log_sha256')}
            if sha256(log).hexdigest()!=extra['log_sha256'] or dict(actual,**extra)!=recorded:
                raise ValueError('capacity proof changed')
            proofs.append(actual)
        if (ep/'input-refusal.json').exists():
            record=s.collect.read(ep/'input-refusal.json');cycle=record['cycle']
            body=s.collect.read(ep/f'wire-{2*cycle:03d}-request.json')
            log=(root/'server/server.log').read_bytes()[record['log_start_byte']:record['log_end_byte']]
            actual=input_refusal.prove(ep,cycle,body['messages'],body['tools'],log)
            extra={k:record[k] for k in ('log_start_byte','log_end_byte','log_sha256')}
            if sha256(log).hexdigest()!=extra['log_sha256'] or dict(actual,**extra)!=record:
                raise ValueError('input-refusal proof changed')
            proofs.append(actual)
        return proofs


def validate_assignments(spec, root, start):
    stage=start['stage'];size=12 if stage=='pilot' else 1 if stage=='development' else 3
    if not re.fullmatch(r'shard-\d{3}',root.name):raise ValueError('invalid shard name')
    shard=int(root.name.split('-')[1])
    scheduled=spec['stages'][stage]['schedule']
    expected=scheduled[(shard-1)*size:shard*size]
    if shard<1 or len(expected)!=size or start['rows']!=expected:
        raise ValueError('recording differs from exact scheduled shard')
    reservations={p.stem:s.collect.read(p) for p in (root/'reservations').iterdir()}
    ordered=[row for row in expected if row['id'] in reservations]
    if ordered!=expected[:len(reservations)]:raise ValueError('reservations are not a scheduled prefix')
    episodes={p.name for p in (root/'episodes').iterdir()}
    if not episodes.issubset(reservations):raise ValueError('unreserved episode')
    for row in ordered:
        record=reservations[row['id']]
        required=dict(stage=stage,assignment=row['id'],mac_assignment_id=row['mac_assignment_id'],
                      package_sha256=start['package_sha256'],shard=root.name)
        if any(record.get(k)!=v for k,v in required.items()):raise ValueError('reservation binding differs')
    return reservations


def replay(manifest,root):
    return replay_recording(package.verify(manifest),manifest,root)


def replay_recording(spec,manifest,root):
    """Internal replay; the caller verifies the matching or development manifest."""
    verify_seal(root)
    start=s.collect.read(root/'start.json');stage=start['stage']
    if start['package_sha256']!=s.digest(manifest):raise ValueError('wrong package for recording')
    cert=s.collect.read(root/'admission.json')
    if (s.digest(root/'admission.json')!=start['admission_sha256'] or cert!=start['admission'] or
        cert.get('accepted') is not True or not cert.get('reviewer') or
        cert.get('package_sha256')!=start['package_sha256'] or
        cert.get('assets_sha256')!=start['assets_sha256'] or cert.get('stage')!=stage or
        cert.get('live_collection_authorized') is not True):
        raise ValueError('recording admission differs')
    assets=s.collect.read(root/'assets.json')
    if s.digest(root/'assets.json')!=start['assets_sha256'] or s.collect.read(root/'runtime.json')['assets']!=assets:
        raise ValueError('runtime assets differ from admission')
    runtime.admit_assets(assets)
    command=runtime.command(assets['model_path'],assets['server_path'],assets['template_path'])
    if s.collect.read(root/'server/launch.json')['command']!=command:
        raise ValueError('runtime command differs from matched Mac settings')
    pins=s.collect.read(s.BASE/'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
    if s.digest(root/'packages.txt')!=pins['dpkg_inventory_sha256']:
        raise ValueError('runtime dependency inventory differs')
    reservations=validate_assignments(spec,root,start)
    blocks={b['id']:b for b in spec['stages'][stage]['blocks']}
    rows=[];interruptions=[]
    for row in start['rows']:
        ep=root/'episodes'/row['id']
        if not ep.exists():
            interruptions.append(dict(id=row['id'],status='reserved_without_episode' if row['id'] in reservations
                                      else 'unopened_or_startup_failure'));continue
        rows.append(replay_episode(root,blocks[row['block_id']],row))
    return dict(stage=stage,assigned=len(start['rows']),rows=rows,interruptions=interruptions,
                independent_acceptance=False,seal_sha256=s.digest(root/'seal.json'))
