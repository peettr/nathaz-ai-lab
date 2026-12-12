"""Independent NumPy parity sweep from +infinity, per watertight shell.
No producer call; count per-triangle intersections with symbolic x-/y- ownership.
"""
from collections import defaultdict
import numpy as np

def reference(V,dims):
    nx,ny,nz=dims
    pts,ids=np.unique(V.reshape(-1,3),axis=0,return_inverse=True)
    ids=np.unique(np.sort(ids.reshape(-1,3),axis=1),axis=0)
    edges=defaultdict(list)
    for i,(a,b,c) in enumerate(ids):
        for e in ((a,b),(b,c),(a,c)):edges[e].append(i)
    nbr=defaultdict(list)
    for a in edges.values():
        if len(a)==2:nbr[a[0]].append(a[1]);nbr[a[1]].append(a[0])
    seen=set();out=np.zeros((nz,ny,nx),bool)
    for i in range(len(ids)):
        if i in seen:continue
        todo=[i];seen.add(i)
        for j in todo:
            for l in nbr[j]:
                if l not in seen:seen.add(l);todo.append(l)
        v=pts[ids[todo]].astype(np.longdouble)
        xa,ya,_=np.maximum(0,np.ceil(v.min((0,1))).astype(int)); xb,yb,_=np.minimum([nx-1,ny-1,nz-1],np.floor(v.max((0,1))).astype(int))
        if xa>xb or ya>yb:continue
        K=max(0,min(nz,int(np.floor(v[:,:,2].max()-1))+1))
        if K==0:continue
        b=np.zeros((K,yb-ya+1,xb-xa+1),bool)
        for t in v:
            x0,y0=np.maximum([xa,ya],np.ceil(t[:,:2].min(0)).astype(int));x1,y1=np.minimum([xb,yb],np.floor(t[:,:2].max(0)).astype(int))
            if x0>x1 or y0>y1:continue
            A=t[1]-t[0];B=t[2]-t[0];det=A[0]*B[1]-A[1]*B[0]
            if det==0:continue
            X,Y=np.meshgrid(np.arange(x0,x1+1,dtype=np.longdouble),np.arange(y0,y1+1,dtype=np.longdouble));inside=np.ones(X.shape,bool)
            side=np.sign(det)
            for a,c in zip(t,np.roll(t,-1,axis=0)):
                dx,dy=(c-a)[:2];e=side*(dx*(Y-a[1])-dy*(X-a[0]));inside&=(e>0)|((e==0)&((side*dy>0)|((dy==0)&(side*dx<0))))
            yy,xx=np.nonzero(inside)
            if not len(xx):continue
            x,y=X[yy,xx]-t[0,0],Y[yy,xx]-t[0,1]
            z=t[0,2]+((x*B[1]-y*B[0])*A[2]+(A[0]*y-A[1]*x)*B[2])/det
            k=np.floor(z-1).astype(int);valid=(k>=0)&(k<K)
            np.logical_xor.at(b,(k[valid],yy[valid]+y0-ya,xx[valid]+x0-xa),True)
        # parity at node counts crossings at or above it, independent of triangle winding
        for k in range(K-2,-1,-1):b[k]^=b[k+1]
        out[:K,ya:yb+1,xa:xb+1]|=b
    return out
