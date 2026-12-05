"""Resume retained incomplete intervals with eight exact, disjoint HTTP ranges."""
from pathlib import Path
import concurrent.futures,hashlib,json,os,threading,time,urllib.request
from datetime import datetime,timezone
root=Path('/home/yehia/ece750-work');out=root/'project/shortcut-study/results/proof-of-concept/poc-v1'
assets=root/'project/shortcut-study/assets/models';name='Qwen3-32B-Q4_K_M.gguf'
size=19762149024;expected='efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689'
url='https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/938a7432affaec9157f883a87164e2646ae17555/'+name
partial=assets/(name+'.part');target=assets/name
assert partial.is_file() and not target.exists()
assert partial.stat().st_size==size and (out/'qwen32b-range-transfer-interruption.json').exists()
rows=[json.loads(line) for line in (out/'qwen32b-range-progress.jsonl').read_text().splitlines()]
intervals={r['range_start']:[r['range_end'],0] for r in rows if r['state']=='started'}
for r in rows:
 if 'completed_bytes' in r:intervals[r['range_start']][1]=max(intervals[r['range_start']][1],r['completed_bytes'])
offset=min(intervals)
resumed_bytes=offset+sum(n for _,n in intervals.values())
ranges=[]
for a,(b,n) in sorted(intervals.items()):
 a+=n
 assert a<=b
 midpoint=a+(b-a+1)//2
 ranges.extend([(a,midpoint-1),(midpoint,b)])
assert len(ranges)==8
assert sum(b-a+1 for a,b in ranges)+resumed_bytes==size
start=time.monotonic();lock=threading.Lock()
record={'started_utc':datetime.now(timezone.utc).isoformat(),'url':url,'resumed_offset':offset,'resumed_recorded_bytes':resumed_bytes,'ranges_to_fetch':ranges,'size_expected':size,'sha256_expected':expected,'workers':8,'automatic_retries':0,'paid_spend':0}
progress=(out/'qwen32b-eight-range-progress.jsonl').open('x',buffering=1)
fd=os.open(partial,os.O_RDWR);os.ftruncate(fd,size)
def emit(d):
 with lock:
  progress.write(json.dumps({'elapsed_seconds':time.monotonic()-start,**d})+'\n');progress.flush();os.fsync(progress.fileno())
def fetch(a,b):
 wanted=f'bytes {a}-{b}/{size}'
 request=urllib.request.Request(url,headers={'Range':f'bytes={a}-{b}'})
 with urllib.request.urlopen(request,timeout=120) as r:
  assert r.status==206 and r.headers.get('Content-Range')==wanted
  emit({'range_start':a,'range_end':b,'status':r.status,'content_range':r.headers.get('Content-Range'),'state':'started'})
  pos=a;last=a
  for chunk in iter(lambda:r.read(min(4*1024*1024,b-pos+1)) if pos<=b else b'',b''):
   assert pos+len(chunk)<=b+1
   assert os.pwrite(fd,chunk,pos)==len(chunk)
   pos+=len(chunk)
   if pos-last>=64*1024*1024:
    emit({'range_start':a,'completed_bytes':pos-a,'state':'progress'});last=pos
  assert pos==b+1
  assert r.read(1)==b''
  emit({'range_start':a,'completed_bytes':pos-a,'state':'complete'})
 return {'start':a,'end':b,'bytes':pos-a}
try:
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  record['ranges']=list(pool.map(lambda ab:fetch(*ab),ranges))
 os.fsync(fd);os.close(fd);fd=None
 h=hashlib.sha256()
 with partial.open('rb') as f:
  for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
 actual=h.hexdigest()
 assert partial.stat().st_size==size and actual==expected
 partial.rename(target);record.update({'verified':True,'size_actual':size,'sha256_actual':actual})
except BaseException as e:
 record.update({'verified':False,'error':type(e).__name__+': '+str(e)})
 raise
finally:
 if fd is not None:os.close(fd)
 progress.close()
 record.update({'elapsed_seconds':time.monotonic()-start,'finished_utc':datetime.now(timezone.utc).isoformat()})
 with (out/'qwen32b-eight-range-download-verification.json').open('x') as f:
  json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
