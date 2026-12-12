import csv, hashlib, json, re
from pathlib import Path
import numpy as np
root = Path('/groups/kareem/[用户]/L26_33_20261208')
old, new = [root/x for x in ('b19c_8ad16e41','b19c_missing13_184x')]
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def log(d):
    return [json.loads(x) for x in (d/'run.stdout').read_text().splitlines() if x.startswith('{')]
a,b = log(old),log(new)
oldkeys={('WIND',i) for i in range(7)}
newkeys={('WIND',i) for i in range(7,10)} | {('EQ',i) for i in range(10)}
plan = [tuple(row) for row in json.loads((new/'planned_keys.json').read_text())]
assert len(plan)==len(newkeys) and set(plan)=={('F196',k,i) for k,i in newkeys}
assert len(oldkeys|newkeys)==20 and not (oldkeys&newkeys)
assert digest(old/'F196.json') == digest(new/'F196.json')
for name in ('inputs.sha256','wind.sha256'):
    def manifest(d): return {y:x for x,y in (line.split(maxsplit=1) for line in (d/name).read_text().splitlines())}
    x,y=manifest(old),manifest(new)
    print('manifest_diff',name,sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k)))
for stage in ('calibrated','spectrum_gate'):
    x,y=([r for r in rows if r['stage']==stage][0] for rows in (a,b))
    if stage=='calibrated':
        assert all(x[k]==y[k] for k in ('factor','mu_median','damper','scale'))
        assert 2<=y['mu_median']<=4
        print(stage,y['factor'],y['mu_median'])
    else:
        assert x['passed'] and y['passed'] and x['by_band_floor']==y['by_band_floor'] and x['seeds']==y['seeds']
        ratio=np.array(y['by_band_floor']); bounds=list(csv.DictReader((new/'production_tolerance_frozen.csv').open()))
        assert ratio.shape==(7,12) and np.isfinite(ratio).all()
        assert all(np.all((float(t['lower'])<=row)&(row<=float(t['upper']))) for t,row in zip(bounds,ratio))
        print(stage,ratio.size)
assert next(r for r in a if r['stage']=='load' and r['index']==7)['sha256']==next(r for r in b if r['stage']=='load' and r['kind']=='WIND' and r['index']==7)['sha256']
print('model_sha',digest(new/'F196.json'))
print('log_sha',digest(new/'run.stdout'))
for d,rows,keys in ((old,a,oldkeys),(new,b,newkeys)):
    m={}
    for s in ('load','solve_complete','checks','rhs_retention','written'):
        sel=[r for r in rows if r['stage']==s and (d==new or (r['kind'],r['index']) in keys)]
        m[s]={(r['kind'],r['index']):r for r in sel}
        assert len(sel)==len(keys) and m[s].keys()==keys,(s,sel)
    worst=[]; rhs=[]; files=set()
    for k in sorted(keys):
        l,c,r,w,v=[m[s][k] for s in ('load','checks','rhs_retention','written','solve_complete')]
        kind,i=k
        assert l['seed']==w['load_seed']==v['load_seed'] and l['amplitude']==w['amplitude'] and re.fullmatch('[0-9a-f]{64}',l['sha256'])
        assert (l['seed'],l['amplitude'])==((None if i==0 else 26331960+i,None) if kind=='WIND' else (263301+i,([.5]*3+[1.]*4+[1.5]*3)[i]))
        p=d/w['output']; arr=np.load(p,mmap_mode='r',allow_pickle=False)
        assert p.name==f'F196_{kind}_{i:02d}.npy' and p.stat().st_size==w['bytes']
        assert w['rate_hz']==100 and not w['full_resolution'] and not c['full_resolution'] and c['peak_exact']
        assert arr.dtype==np.float32 and arr.shape==(60001 if kind=='WIND' else 4001,25) and np.isfinite(arr).all()
        ref=np.array(w['peak_native'][12:24]); er=np.abs(np.max(np.abs(arr[:,12:24]),axis=0)-ref)/ref
        assert np.allclose(er,c['by_floor'],rtol=0,atol=5e-13) and er.max()<=0.01
        worst.append((float(er.max()),kind,i,int(er.argmax())+1)); files.add(p.name)
        assert bool(r['full_archive'])==bool(v['fallback_steps'])
        if r['full_archive']:
            q=d/r['file']; t=np.load(q,mmap_mode='r',allow_pickle=False)
            assert q.name==p.stem+'.rhs.npy' and len(t)==v['residual_samples'] and np.isfinite(t).all()
            rhs.append(q.name); files.add(q.name)
        print('key',kind,i,l['seed'],l['amplitude'],l['sha256'],p.stat().st_size,digest(p),v['fallback_steps'])
    assert files=={p.name for p in d.glob('F196_*.npy')}
    regular=[p for p in d.rglob('*') if not p.is_symlink() and p.is_file()]
    size=sum(p.stat().st_size for p in regular)
    print('root',d.name,'passed',len(keys),'worst',max(worst),'rhs',rhs,'regular',len(regular),'bytes',size,'refund',134000000-size)
    if d==new:
        end=[r for r in rows if r['stage']=='end']; assert len(end)==1 and end[0]['written']==13 and end[0]['failed']==0
        assert (d/'run.exitcode').read_text().strip()=='0'
        assert {r['kind'] for r in rows if r['stage']=='loader'}=={'WIND','EQ'}
        print('end',end[0])
