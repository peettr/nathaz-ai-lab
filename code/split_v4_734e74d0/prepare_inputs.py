"""Create new v4 sources from pinned local references; never changes originals."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'split_v3_b999d4d5'
ORIG = HERE.parent.parent / 'recal_v2'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def read(p, digest):
    b = p.read_bytes()
    if sha(b) != digest:
        raise ValueError(f'baseline hash mismatch: {p}')
    return b.decode()

def one(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f'non-unique anchor: {old!r}')
    return s.replace(old, new)

g = read(ORIG/'generate_mms.py','af7b721db0580321306d0438393353a811f0818130ad571ef914333be33a3577')
g = one(g,'beta_star,a1,b1,c1=.09,.31,1.,10.','beta_star,a1,b1,c1=.09,.31,0.,10.')
g = one(g,'M=(a1*O).mx(b1*f2*(s2.mx(1e-30)**.5))\n    nut=a1*K/M','M=a1*O\n    nut=K/O')
b = read(ORIG/'build_cases.py','d90f72d5f46100ec9e86e74f35fcd83bcc63fa466361455041f293fa27793288')
b = one(b,'kOmegaSSTCoeffs { F3 false; }','kOmegaSSTCoeffs { F3 false; b1 0; }')
f = read(BASE/'calibration_fixture_retry03.py','1ab88f94f134a12b9959a0c3dccce35b05976d84dfd6cb24ce4429857a68bbfe')
s = read(BASE/'score_split_grid.py','b0692cfd9d124db0b8cffb10937ffb61305007809a7fcacc517f2906ddf99bba')
s = one(s, "if any(set(r)!=set(range(1,end+1)) for r in rows.values()):", "if any(set(r)-{0}!=set(range(1,end+1)) for r in rows.values()):")
s = one(s, "    v,w=(parser(p,size) for p in paths[1:]); err=np.linalg.norm(w-truth)\n", "    v,w=(parser(p,size) for p in paths[1:])\n    for name,t,a,b in ((('U',truth[:,0],v[:,0],w[:,0]),('W',truth[:,2],v[:,2],w[:,2])) if f=='U' else ((f,truth,v,w),)):\n        err=np.linalg.norm(b-t)\n        if not np.isfinite([np.linalg.norm(a-t),err,np.linalg.norm(b-a)]).all() or min(err,np.linalg.norm(a-t),np.linalg.norm(t))<=0: raise ValueError('unexpected zero or nonfinite reference difference')\n        fields[name]=dict(relative_L2=float(err/np.linalg.norm(t)),late_drift_over_final_error=float(np.linalg.norm(b-a)/err),nonfinite=0,cells=size)\n        if a_mode=='kw': fields[name].update(checkpoint_changed=[rows[f][step] for step in (early,end)],peak_changed=max(rows[f].values()))\n")
# Use distinct names for field arrays and CLI arguments.
s = s.replace('for name,t,a,b in', 'for name,t,v0,v1 in').replace('np.linalg.norm(b-t)','np.linalg.norm(v1-t)').replace('np.linalg.norm(a-t)','np.linalg.norm(v0-t)').replace('np.linalg.norm(b-a)','np.linalg.norm(v1-v0)').replace("if a_mode=='kw'", "if a.mode=='kw'")
start=s.index('    if not np.isfinite([np.linalg.norm(v-truth)')
end=s.index('print(json.dumps',start)
s=s[:start]+s[end:]
a=(BASE/'aggregate_calibration.py').read_text()
a=one(a,"MODES = {'U':'up', 'k':'kw', 'omega':'kw'}","MODES = {'U':'up', 'W':'up', 'k':'kw', 'omega':'kw'}")
a=one(a,'if grids not in ([16,32,64,128], [16,32,64,128,256]):','if grids != [16,32,64,128,256]:')
a=one(a,'narrow_margin=(0<=p-1.8<.2)','narrow_margin=(0<=p-1.8<.1)')
files={'generate_mms.py':g,'build_cases.py':b,'calibration_fixture.py':f,'score_split_grid.py':s,'aggregate_calibration.py':a}
for name,text in files.items():
    compile(text,name,'exec')
out=HERE/'staged_inputs'
out.mkdir()
for name,text in files.items():
    with (out/name).open('x') as stream: stream.write(text)
with (out/'SHA256SUMS').open('x') as stream:
    for name in sorted(files): stream.write(f'{sha((out/name).read_bytes())}  {name}\n')
print(out)
