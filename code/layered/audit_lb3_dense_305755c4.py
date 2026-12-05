"""Refine the branch-margin check in bounded memory, including domain boundaries."""
import sys,json
sys.dont_write_bytecode=True
sys.path.insert(0,'/groups/kareem/[用户]/L22_6/L22_6_T11_private/layered/lb3_20261130_01')
from generate_lb0_mms import primitive
import numpy as np
f=primitive(); x=np.linspace(0,4,4097); zs=np.linspace(0,1,2049)
rows={str(c):{'max':-1,'min':float('inf'),'active':0,'points':0} for c in (.01,.025,.05,1.)}
for zz in np.array_split(zs,128):
    X,Z=np.meshgrid(x,zz); u,w,k,o=f(X,Z); d=np.maximum(Z,1e-12)
    S=np.sqrt(np.maximum(2*u[1]**2+2*w[2]**2+(u[2]+w[1])**2,1e-30)); A=np.maximum(2*np.sqrt(k[0])/(.09*d),500*1.5e-5/(d*d))
    for c in (.01,.025,.05,1.):
        R=.31*c*o[0]/(np.tanh(np.minimum(A/(c*o[0]),100.)**2)*S)
        assert np.isfinite(R).all()
        row=rows[str(c)]; i,j=np.unravel_index(np.argmax(R),R.shape)
        if R[i,j]>row['max']: row.update(max=float(R[i,j]),max_at=[float(X[i,j]),float(Z[i,j])])
        row['min']=min(row['min'],float(np.min(R))); row['active']+=int(np.count_nonzero(R<1)); row['points']+=R.size
print(json.dumps(rows,indent=2))
