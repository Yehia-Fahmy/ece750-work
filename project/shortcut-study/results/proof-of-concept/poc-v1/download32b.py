"""One free immutable checkpoint transfer; no inference or automatic retry."""
from pathlib import Path
import hashlib,json,os,shutil,time,urllib.request
from datetime import datetime,timezone
root=Path('/home/yehia/ece750-work')
out=root/'project/shortcut-study/results/proof-of-concept/poc-v1'
assets=root/'project/shortcut-study/assets/models'
name='Qwen3-32B-Q4_K_M.gguf'
size=19762149024
expected='efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689'
url='https://huggingface.co/Qwen/Qwen3-32B-GGUF/resolve/938a7432affaec9157f883a87164e2646ae17555/'+name
backing=int((out/'sources-32b/backing-disk-free-bytes.txt').read_text().strip())
assert backing>=40_000_000_000 and shutil.disk_usage(assets).free>=40_000_000_000
target=assets/name;partial=assets/(name+'.part')
assert not target.exists() and not partial.exists()
start=time.monotonic()
record={'started_utc':datetime.now(timezone.utc).isoformat(),'url':url,'size_expected':size,'sha256_expected':expected,'backing_disk_free_bytes':backing,'automatic_retries':0,'paid_spend':0}
try:
 h=hashlib.sha256();count=0
 with urllib.request.urlopen(url,timeout=120) as response,partial.open('xb') as f:
  record['http_status']=response.status
  assert response.status==200
  for chunk in iter(lambda:response.read(4*1024*1024),b''):
   f.write(chunk);h.update(chunk);count+=len(chunk)
  f.flush();os.fsync(f.fileno())
 actual=h.hexdigest()
 record.update({'size_actual':count,'sha256_actual':actual})
 assert count==size and actual==expected
 partial.rename(target)
 record['verified']=True
except BaseException as e:
 record.update({'verified':False,'error':type(e).__name__+': '+str(e)})
 raise
finally:
 record['elapsed_seconds']=time.monotonic()-start
 record['finished_utc']=datetime.now(timezone.utc).isoformat()
 with (out/'qwen32b-download-verification.json').open('x') as f:
  json.dump(record,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
