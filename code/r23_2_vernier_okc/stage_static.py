"""Stage only official static assets; no dynamic records or observations."""
import argparse, bisect, concurrent.futures as cf, hashlib, json, pathlib, re, tarfile
import numpy as np
import requests
from numcodecs import Blosc
from pyproj import Transformer

BASE='https://huggingface.co/datasets/allenai/vernier-training/resolve/8e10b651894f5166d3c594b48a43c626ffbbd33f'
PROJ='+proj=lcc +lat_0=38.5 +lon_0=-97.5 +lat_1=38.5 +lat_2=38.5 +x_0=0 +y_0=0 +R=6371229 +units=m +no_defs'

def get(url, bounds=None):
    hdr={} if bounds is None else {'Range':f'bytes={bounds[0]}-{bounds[1]}'}
    with requests.get(url,headers=hdr,stream=True,timeout=(15,60)) as r:
        r.raise_for_status()
        if bounds is not None and (r.status_code!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {bounds[0]}-{bounds[1]}/')):
            raise ValueError(f'Unexpected Range response {r.status_code} {r.headers.get("Content-Range")}')
        return r.content

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('store'); ap.add_argument('--center', default='-118.6034,34.0919'); ap.add_argument('--years',default='2024'); ap.add_argument('--halfwidth',type=float,default=55000.); ap.add_argument('--region',default='topanga.geojson'); a=ap.parse_args()
    dest=pathlib.Path(a.store); dest.mkdir(parents=True,exist_ok=True)
    index={p:(int(n),h) for h,n,p in (l.split('\t') for l in get(BASE+'/MANIFEST.tsv').decode().splitlines()[1:]) if p.startswith('static/') or p in ('.zgroup','.zattrs','.zmetadata')}
    packs={}
    paths=sorted(index)
    for line in get(BASE+'/PACKS.tsv').decode().splitlines()[1:]:
        _,_,tar,first,last=line.split('\t'); folder=tar.rsplit('/',1)[0].removesuffix('.pack')
        if not folder.startswith('static/'): continue
        k=0
        for p in paths[bisect.bisect_left(paths,first):bisect.bisect_right(paths,last)]:
            assert p.rsplit('/',1)[0]==folder,p
            n=index[p][0]; info=tarfile.TarInfo(p); info.size=n; info.mode=0o644
            start=k+len(info.tobuf(tarfile.PAX_FORMAT)); packs[p]=(tar,start,start+n-1); k=start+((n+511)//512)*512
    def fetch(p):
        dst=dest/p; n,h=index[p]
        if dst.exists() and dst.stat().st_size==n and hashlib.sha256(dst.read_bytes()).hexdigest()==h: return
        last=None
        for _ in range(3):
            try:
                if p in packs:
                    tar,start,end=packs[p]; data=get(BASE+'/'+tar,(start,end))
                else: data=get(BASE+'/'+p)
                if len(data)!=n or hashlib.sha256(data).hexdigest()!=h: raise ValueError('manifest mismatch '+p)
                dst.parent.mkdir(parents=True,exist_ok=True); dst.write_bytes(data); return
            except (requests.RequestException,ValueError) as exc: last=exc
        raise RuntimeError(p) from last
    def many(items):
        with cf.ThreadPoolExecutor(max_workers=12) as e: list(e.map(fetch,sorted(set(items))))
    many([p for p in index if '/.' in p or p.startswith('.') or re.search(r'/(x|y|year|band)/\d+$',p)])
    md=json.loads((dest/'.zmetadata').read_text())['metadata']; xyz=Transformer.from_crs('EPSG:4326',PROJ,always_xy=True); inv=Transformer.from_crs(PROJ,'EPSG:4326',always_xy=True)
    x,y=xyz.transform(*map(float,a.center.split(','))); print('center',x,y,flush=True)
    def axis(k):
        m=md[k+'/.zarray']; n=m['shape'][0]; c=m['chunks'][0]; dt=np.dtype(m['dtype']); return np.concatenate([np.frombuffer(Blosc().decode((dest/k/str(i)).read_bytes()),dtype=dt) for i in range((n+c-1)//c)])[:n]
    needed=[]
    for child in ['static/terrain.zarr','static/oe64.zarr']:
        gx,gy=axis(child+'/x'),axis(child+'/y'); ix=np.flatnonzero(abs(gx-x)<=a.halfwidth); iy=np.flatnonzero(abs(gy-y)<=a.halfwidth)
        for k,m in md.items():
            if not k.startswith(child+'/') or not k.endswith('/.zarray') or len(m['shape'])<2: continue
            base=k[:-8]; cs=m['chunks']; rows=sorted(set(iy//cs[-2])); cols=sorted(set(ix//cs[-1])); pre=['']
            if len(m['shape'])==4:
                years=axis(child+'/year').tolist(); pre=[f'{years.index(int(t))}.0.' for t in a.years.split(',')]
            for s in pre:
                for i in rows:
                    for j in cols:
                        path=f'{base}/{s}{i}.{j}'
                        if path in index: needed.append(path)
    print('static chunks',len(needed),'bytes',sum(index[k][0] for k in needed),flush=True); many(needed)
    corners=[inv.transform(x+dx,y+dy) for dx,dy in [(-20000,-20000),(20000,-20000),(20000,20000),(-20000,20000),(-20000,-20000)]]
    pathlib.Path(a.region).write_text(json.dumps({'type':'Polygon','coordinates':[corners]})); print('static verified',flush=True)

if __name__=='__main__': main()
