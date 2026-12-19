import json,hashlib,numpy as np
from pathlib import Path
from scipy.signal import resample_poly
out=[]
for folder in ['w9_F164_F180_a4685c9d','diag_F164_9aca5655']:
 p=Path(folder); raw=(p/'run.stdout').read_bytes(); rows=[json.loads(l) for l in raw.splitlines() if l.startswith(b'{')];assert int((p/'run.exitcode').read_text())==0 and rows[-1]['failed']==0
 def get(s):
  [r]=[r for r in rows if r.get('stage')==s and r.get('case')=='F164' and r.get('kind')=='WIND' and r.get('index')==1];return r
 w=get('written'); c=get('checks');assert c['peak_exact'] and w['rate_hz']==500 and len(w['peak_native'])==17
 f=p/w['output']; x=np.load(f,allow_pickle=False,mmap_mode='r');assert x.shape==(300001,17) and np.isfinite(x).all() and f.stat().st_size==w['bytes']
 a=np.array(w['peak_native'][8:16]);assert np.array_equal(abs(x[:,8:16]).max(0),a.astype(x.dtype));y=resample_poly(x,1,5,axis=0,padtype='line').astype('<f4');e=abs(abs(y[:,8:16]).max(0)-a)/a
 out.append(dict(root=folder,log=hashlib.sha256(raw).hexdigest(),load=get('load')['sha256'],peak=a.tolist(),err100_pct=(np.array(c['by_floor'])*100).tolist(),replay_pct=(100*e).tolist(),full_diag=get('rhs_retention')['full_archive'],sha=hashlib.sha256(f.read_bytes()).hexdigest()))
assert out[0]['load']==out[1]['load'];a,b=[np.array(r['peak']) for r in out];m=np.maximum(a,b);d=np.divide(abs(a-b),m,out=np.zeros_like(a),where=m>0);print(json.dumps(dict(records=out,diff_pct=(100*d).tolist(),worst=int(d.argmax()+1),passed=bool((d<=.001).all())),allow_nan=False))