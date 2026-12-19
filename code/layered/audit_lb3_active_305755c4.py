"""Compare smooth all-active candidates using the private CRC generator, read only."""
import sys,json
sys.dont_write_bytecode=True
from pathlib import Path
p=Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb3_20261130_01/generate_lb0_mms.py')
sys.path.insert(0,str(p.parent))
import numpy as np
s=p.read_text(); anchor='.18+.8*(5*z+10*z*z)'; assert s.count(anchor)==1
X,Z=np.meshgrid((np.arange(512)+.5)/128,(np.arange(128)+.5)/128)
XX,ZZ=np.meshgrid(np.linspace(0,4,1025),np.linspace(0,1,257))
rows=[]
for c in (.01,.025,.05,.10,.15,.20,.25):
    d={'__name__':'audit'}; exec(compile(s.replace(anchor,f'{c}*({anchor})'),str(p),'exec'),d)
    u,w,k,o=d['primitive']()(XX,ZZ); dist=np.maximum(ZZ,1e-12)
    S=np.sqrt(np.maximum(2*u[1]**2+2*w[2]**2+(u[2]+w[1])**2,1e-30))
    F2=np.tanh(np.minimum(np.maximum(2*np.sqrt(k[0])/(.09*o[0]*dist),500*d['NU']/(dist**2*o[0])),100)**2)
    R=.31*o[0]/(F2*S); i,j=np.unravel_index(np.argmax(R),R.shape)
    F=d['evaluate'](X,Z); u,w,k,o=d['primitive']()(X,Z); norm=lambda a:float(np.sqrt(np.mean(np.asarray(a)**2)))
    rows.append(dict(scale=c,R_min=float(R.min()),R_max=float(R[i,j]),at=[float(XX[i,j]),float(ZZ[i,j])],points=R.size,S_min=float(S.min()),active_fraction=float(np.mean(R<1)),min_omega=float(c*.18), W_U_vec=norm(np.stack((F['W']*u[2],F['W']*w[2])))/norm(np.stack((F['Su'],F['Sw']))),W_k=norm(F['W']*k[2])/norm(F['Sk']),W_omega=norm(F['W']*o[2])/norm(F['Somega']),CD_omega=norm((1-F['F1'])*F['CD'])/norm(F['Somega'])))
print(json.dumps(rows,indent=2))
