"""Read-only analytic SST branch audit; execute against the old private CRC package."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import json
import hashlib
base = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb3_20261130_01')
sys.path.insert(0, str(base))
import numpy as np
from generate_lb0_mms import primitive, NU

def ratio(x,z,scale=1):
    u,w,k,o=primitive()(x,z)
    d=np.maximum(z,1e-12)
    om=scale*o[0]
    S=np.sqrt(np.maximum(2*u[1]**2+2*w[2]**2+(u[2]+w[1])**2,1e-30))
    F2=np.tanh(np.minimum(np.maximum(2*np.sqrt(k[0])/(.09*om*d),500*NU/(d*d*om)),100.)**2)
    return .31*om/(F2*S)

def summary(R):
    assert np.isfinite(R).all()
    return {'quantiles_min_p01_p05_p50_p95_p99_max':np.quantile(R,[0,.01,.05,.5,.95,.99,1]).tolist(), 'active_cells':int((R<1).sum()), 'cells':R.size, 'active_fraction':float((R<1).mean())}

out={'definition':'R=a1*omega/(b1*F2*S); active if R<1', 'generator_sha256':hashlib.sha256((base/'generate_lb0_mms.py').read_bytes()).hexdigest(), 'centres':{}}
for n in (16,32,64,128,256):
    X,Z=np.meshgrid((np.arange(4*n)+.5)/n,(np.arange(n)+.5)/n)
    out['centres'][f'{4*n}x{n}']=summary(ratio(X,Z))
x=np.linspace(0,4,2049); z=np.linspace(0,1,513)
X,Z=np.meshgrid(x,z); R=ratio(X,Z)
parts=[]
for grid0,grid1,r0,r1 in [(X[:,:-1],X[:,1:],R[:,:-1],R[:,1:])]:
    i,j=np.nonzero((r0<1)!=(r1<1)); t=(1-r0[i,j])/(r1[i,j]-r0[i,j]); parts.append(np.c_[grid0[i,j]+t*(grid1[i,j]-grid0[i,j]),Z[i,j]])
i,j=np.nonzero((R[:-1,:]<1)!=(R[1:,:]<1)); t=(1-R[i,j])/(R[i+1,j]-R[i,j]); parts.append(np.c_[X[i,j],Z[i,j]+t*(Z[i+1,j]-Z[i,j])]); P=np.concatenate(parts)
out['switch']={'linear_edge_crossings':len(P),'x_range': [float(P[:,0].min()),float(P[:,0].max())], 'z_range': [float(P[:,1].min()),float(P[:,1].max())], 'z_at_x':{str(float(X[0,j])):parts[1][parts[1][:,0]==X[0,j],1].tolist() for j in (0,256,512,640,768,1024,1536,2048)}}
# Uniform uplift candidates. Closed-domain branch margin sampled including walls.
out['omega_scale_design_scan']={str(c):summary(ratio(X,Z,c)) for c in (16,32,64,128,256,512,1024)}
print(json.dumps(out,indent=2))
