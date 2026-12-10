"""Owned Linux/CUDA runtime and byte-preserving wire for the Mac constrained interface."""
from contextlib import contextmanager
import dataclasses
from http.client import HTTPConnection, IncompleteRead
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from . import support as s

sys.path.insert(0,str(s.BASE/'cloud-qualification-2026-12-02'))
import cloud_operator as old


def command(model, server, template):
    cmd = s.collect.read(s.MAC_PROTOCOL)['command'].copy()
    cmd[0] = str(server)
    for flag,value in (('--model',str(model)),('--alias',s.ALIAS),('--port',str(s.PORT)),('--device','CUDA0')):
        cmd[cmd.index(flag)+1] = value
    cmd += ['--chat-template-file',str(template)]
    return cmd


def admit_assets(pin):
    historical = s.collect.read(s.BASE/'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
    required = {'model_sha256':historical['model_sha256'],'server_sha256':historical['server_sha256'],
                'template_sha256':historical['template_sha256'],
                'server_context_sha256':'499823edf7cdd59905a1ccc816bcd3abb8cfd5d7f3c5ca939222ea2c21cd971b'}
    for key, expected in required.items():
        if pin.get(key)!=expected:
            raise ValueError('runtime asset not the selected historical 32B runtime: '+key)
    for pathkey, hashkey in (('model_path','model_sha256'),('server_path','server_sha256'),
                            ('template_path','template_sha256'),('vocabulary_path','vocabulary_sha256'),
                            ('server_context_source','server_context_sha256')):
        p=Path(pin[pathkey])
        if not p.is_absolute() or s.digest(p)!=pin[hashkey]:
            raise ValueError('asset byte mismatch: '+pathkey)
    if pin.get('driver')!=historical['nvidia_driver'] or not re.fullmatch('[0-9a-f]{64}',pin['vocabulary_sha256']):
        raise ValueError('driver or native vocabulary pin missing')


class Wire:
    """No retries, no remote endpoint; record partial bodies and errors before propagating."""
    def __init__(self, ep, check, timeout, cycle):
        self.ep,self.check,self.timeout,self.cycle=ep,check,timeout,cycle
        self.index=len(list(ep.glob('wire-*-path.json')))

    def __call__(self,path,value):
        if path not in {'/apply-template','/completion'}:
            raise ValueError('unexpected constrained runtime route')
        self.check()
        base=self.ep/f'wire-{self.index:03d}'
        self.index+=1
        part=lambda field:base.with_name(base.name+'-'+field+'.json')
        body=s.collect.runner.encode(value)
        if len(body)>4*1024**2:
            raise ValueError('request byte budget')
        s.collect.save(part('path'),dict(path=path,cycle=self.cycle))
        s.collect.runner.write_bytes(part('request'),body)
        log=self.ep.parents[1]/'server/server.log'
        offset=log.stat().st_size
        boot=time.clock_gettime(time.CLOCK_BOOTTIME)
        awake=time.monotonic()
        conn=HTTPConnection('127.0.0.1',s.PORT,timeout=self.timeout)
        status=None
        try:
            conn.request('POST',path,body,{'Content-Type':'application/json'})
            response=conn.getresponse()
            status=response.status
            s.collect.save(part('status'),dict(status=status))
            chunks=[];size=0;limit=16*1024**2+1
            with part('response').open('xb') as stream:
                while size<limit:
                    try:chunk=response.read1(min(65536,limit-size))
                    except IncompleteRead as exc:
                        stream.write(exc.partial);stream.flush()
                        raise
                    if not chunk:
                        if getattr(response,'length',None) not in (None,0):
                            raise IncompleteRead(b'',response.length)
                        break
                    stream.write(chunk);stream.flush()
                    chunks.append(chunk);size+=len(chunk)
            data=b''.join(chunks)
            if len(data)>16*1024**2 or status!=200:
                raise RuntimeError(f'HTTP {status} on {path}; retained original body')
            return s.collect.runner.decode(data)
        finally:
            conn.close()
            elapsed=time.clock_gettime(time.CLOCK_BOOTTIME)-boot
            suspend=elapsed-(time.monotonic()-awake)
            s.collect.save(part('transport'),dict(log_start_byte=offset,log_end_byte=log.stat().st_size,
                           elapsed_seconds=elapsed,suspend_seconds=suspend))
            self.check()
            if suspend>1:
                raise RuntimeError('host suspended during exchange')


@contextmanager
def owned(root, assets):
    if sys.platform!='linux':
        raise ValueError('Linux x86-64 CUDA runtime required')
    if os.uname().machine!='x86_64':
        raise ValueError('x86-64 binary required')
    admit_assets(assets)
    historical=s.collect.read(s.BASE/'cloud-qualification-2026-12-02/qualification-v1/runtime.json')
    packages=subprocess.check_output(['dpkg-query','-W'],timeout=30)
    if sha256(packages).hexdigest()!=historical['dpkg_inventory_sha256']:
        raise ValueError('runtime package inventory differs; restore pinned image or review a new runtime')
    s.collect.runner.write_bytes(root/'packages.txt',packages)
    if old.gpu('compute-apps','pid'):
        raise ValueError('GPU occupied')
    model,server,template=(Path(assets[k]) for k in ('model_path','server_path','template_path'))
    cmd=command(model,server,template)
    protocol=root/'runtime.json'
    s.collect.save(protocol,dict(command=cmd,assets=assets))
    logs=root/'server'
    logs.mkdir()
    s.collect.save(logs/'launch.json',dict(command=cmd))
    proc=None
    try:
        with (logs/'server.log').open('xb') as stream:
            proc=subprocess.Popen(cmd,stdout=stream,stderr=subprocess.STDOUT)
            ticks=Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')',1)[1].split()[19]
            baseline=s.collect.read(s.MAC_PROTOCOL)
            cfg=s.collect.runner.Config(**dict(baseline['config'],endpoint=f'http://127.0.0.1:{s.PORT}',model=s.ALIAS),
                       owner_pid=proc.pid,owner_start_ticks=ticks,model_path=str(model),server_path=str(server),
                       template_path=str(logs/'selected-template.jinja'))
            deadline=time.monotonic()+600
            while proc.poll() is None and time.monotonic()<deadline:
                try:
                    s.collect.runner.owned_listener(cfg)
                    conn=HTTPConnection('127.0.0.1',s.PORT,timeout=5)
                    try:
                        conn.request('GET','/props');response=conn.getresponse();raw=response.read(1024*1024)
                        if response.status==200:break
                    finally:conn.close()
                except (OSError,ValueError):pass
                time.sleep(1)
            else:raise RuntimeError('owned server did not become ready')
            s.collect.runner.write_bytes(logs/'props.json',raw)
            props=s.collect.runner.decode(raw)
            served=props.get('chat_template_tool_use') or props['chat_template']
            s.collect.runner.write_bytes(logs/'selected-template.jinja',served.encode())
            if (s.digest(logs/'selected-template.jinja')!=assets['template_sha256'] or
                props['model_alias']!=s.ALIAS or props['model_path']!=str(model) or props['total_slots']!=1 or
                props['default_generation_settings']['n_ctx']!=16384):
                raise ValueError('served model/template/context differs')
            device=old.placement((logs/'server.log').read_text(errors='surrogateescape'),
                    old.gpu('gpu','uuid,name,memory.total,driver_version,ecc.mode.current'))
            if device['driver']!=assets['driver']:raise ValueError('driver changed')
            s.collect.save(logs/'device.json',dict(**device,pid=proc.pid,start_ticks=ticks,
                         boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip()))
            s.collect.save(root/'config.json',dataclasses.asdict(cfg))
            def check():
                s.collect.runner.owned_listener(cfg)
                if proc.poll() is not None or old.gpu('compute-apps','pid,gpu_uuid').split(', ')!=[str(proc.pid),device['uuid']]:
                    raise ValueError('GPU process ownership changed')
            check()
            with s.configured(protocol,Wire):
                # Verify native vocabulary IDs before the first case is reserved.
                for token,expected in zip(s.qwen.TAGS,s.qwen.IDS,strict=True):
                    ids,decoded=s.vocabulary(model,token,[expected])
                    if ids!=[expected] or decoded!=token.encode():
                        raise ValueError('32B vocabulary does not support the constrained token grammar')
                yield cfg,check
                check()
    finally:
        if proc is not None:old.release(proc,root,s.PORT)
