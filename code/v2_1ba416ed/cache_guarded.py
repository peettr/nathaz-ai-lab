import os,json,hashlib,csv,io,shutil,time
from pathlib import Path
from functools import lru_cache
import numpy as np
from forcing import digest,earthquake,wind_sample,force_data,load_wind,DT
from pilot_io import decimate
from instantiate_geometry_v2 import frame
from frame_linear_graph import build
from data100 import response,geometry

quake=lru_cache(10)(earthquake)
root=Path(__file__).resolve().parent

def gate():
    if shutil.disk_usage(root).free<470000000000: raise RuntimeError('disk gate')

from quota import reserve

def main():
    inputs=list(root.iterdir())
    assert all(p.is_file() and not p.is_symlink() for p in inputs)
    used=sum(p.stat().st_size for p in inputs)
    assert used<=10000000
    # Reserve log, exit marker, directory growth and both JSON files
    used,count=reserve(used,len(inputs),32000000,8)
    manifest=root/'m1.jsonl'
    assert digest(manifest)=='09befa6206f0f5daab2acd90b5ad9be40eabb9de294b59fba97d74b7c315384f'
    rows=list(map(json.loads,manifest.open())); G=geometry()
    assert [(r['frame'],r['kind'],r['index']) for r in rows if not r['load_sha256']]==[('F234','WIND',i) for i in range(4)]
    wind=load_wind(); prev=None; total=0; seen=set(); dev=[]; audit=[]
    stats={k:np.zeros((2,3)) for k in ('WIND','EQ')}
    for split in ('train','validation','geometry_holdout','iid_reference'):
        gate(); (root/split).mkdir(mode=0o700)
    for r in rows:
        c,k,i,s=r['frame'],r['kind'],r['index'],r['split']
        assert s==G[c]['split'] and r['status']=='accepted'
        if not r['load_sha256']: continue
        key=f'{c}_{k}_{i:02d}.npy'; assert key not in seen; seen.add(key)
        n=int(G[c]['floor_count'])
        if k=='EQ': vals=np.asarray(quake(r['seed'])[0])*r['amp']
        else:
            if c!=prev:
                g=frame(G[c]); graph=build(g,1.) # only heights enter force_data
                nodes=[min(graph['floors'][j],key=lambda a:a[1]['x_m'])[0] for j in sorted(graph['floors'])]
                z=np.asarray([graph['xy'][j][1] for j in nodes]); raw=force_data('wind',wind,g,graph,nodes,None); prev=c
            vals=raw if i==0 else wind_sample(raw,z,DT,r['seed'],band_values=True)[0]
        actual=hashlib.sha256(np.asarray(vals,dtype='<f8').tobytes()).hexdigest()
        if actual!=r['load_sha256']: raise RuntimeError(('HASH_STOP',key,actual,r['load_sha256']))
        x=decimate(vals.reshape(len(vals),-1),slice(None),5)[0]
        assert x.shape==((4001,1) if k=='EQ' else (60001,n)) and np.isfinite(x).all()
        b=io.BytesIO(); np.save(b,np.ascontiguousarray(x),allow_pickle=False); data=b.getvalue(); total+=len(data)
        assert total<=1837765176
        assert x.dtype==np.dtype("<f4")
        used,count=reserve(used,count,len(data))
        gate(); path=root/s/key
        with path.open('xb') as f: f.write(data)
        sha=hashlib.sha256(data).hexdigest(); assert digest(path)==sha
        audit.append([s,key,actual,sha,len(data)])
        print(len(seen),key,actual,sha,len(data),flush=True)
        if s in ('train','validation'): dev.append(dict(r,cache_sha256=sha))
        if s=='train':
            y=response(r,n)
            for j,a in enumerate((y[:,:n],y[:,n:2*n],y[:,-1])):
                stats[k][:,j]+=[np.square(a,dtype=np.float64).sum(),a.size]
    assert len(seen)==1036 and len(dev)==780 and total==1837765176
    scales={k:np.sqrt(v[0]/v[1]).tolist() for k,v in stats.items()}
    assert all(min(v)>0 for v in scales.values())
    gate()
    for name,obj in [('audit',audit),('dev',dict(scales=scales,rows=dev))]:
        blob=json.dumps(obj,allow_nan=False).encode()
        assert len(blob)<=8000000
        gate()
        with (root/(name+'.json')).open('xb') as f: f.write(blob)
    print('COMPLETE',len(audit),total,scales,digest(root/'dev.json'),flush=True)
if __name__=='__main__': main()
