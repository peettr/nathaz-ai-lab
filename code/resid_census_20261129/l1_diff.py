import numpy as np,re,sys
B=sys.argv[1]+'/'
def lab(p):
    t=open(p).read(); m=re.search(r'\n(\d+)\s*\n\(',t); return np.array(t[m.end():].split(')')[0].split(),int)
def intern(p):
    t=open(p).read(); t=t[t.index('internalField'):]; m=re.search(r'List<(\w+)>\s*(\d+)\s*\(',t); n=int(m[2]); b=t[m.end():t.index('boundaryField')]
    return np.array(re.sub(r'[();]',' ',b).split(),float)[:n*(3 if m[1]=='vector' else 1)].reshape(n,-1)
P=B+'constant/polyMesh/'
t=open(P+'points').read(); m=re.search(r'\n(\d+)\s*\n\(',t); pts=np.array(re.sub(r'[()]',' ',t[m.end():]).split()[:3*int(m[1])],float).reshape(-1,3)
t=open(P+'faces').read(); F=np.array(re.sub(r'[()]',' ',' '.join(re.findall(r'4\((\d+ \d+ \d+ \d+)\)',t))).split(),int).reshape(-1,4)
own=lab(P+'owner'); nei=lab(P+'neighbour'); nc=own.max()+1; ni=len(nei); assert len(F)==len(own),(len(F),len(own))
# OpenFOAM-type volume centroids of the thin prism: area centroid from the front patch
fr=re.search(r'front\s*\{[^}]*nFaces\s+(\d+);\s*startFace\s+(\d+)',open(P+'boundary').read()); n,s=int(fr[1]),int(fr[2])
q=pts[F[s:s+n]][:,:,:2]; x,y=q[:,:,0],q[:,:,1]; x2,y2=np.roll(x,-1,1),np.roll(y,-1,1); cr=x*y2-x2*y; A=cr.sum(1)/2
cc=np.zeros((nc,2)); cc[own[s:s+n]]=np.c_[((x+x2)*cr).sum(1)/6/A,((y+y2)*cr).sum(1)/6/A]
v=pts[F[:ni]]; N=np.cross(v[:,2]-v[:,0],v[:,3]-v[:,1]); d=np.c_[cc[nei]-cc[own[:ni]],np.zeros(ni)]
c=(N*d).sum(1)/np.linalg.norm(N,axis=1)/np.linalg.norm(d,axis=1); ang=np.degrees(np.arccos(np.clip(c,-1,1)))
print('cells',nc,'internal faces',ni,'non-orth max %.4f mean %.4f n>70 %d n>44 %d'%(ang.max(),ang.mean(),(ang>70).sum(),(ang>44).sum()))
k=ang.argmax();print('max non-orth face at',cc[own[k]],cc[nei[k]])
hi=np.unique(np.r_[own[:ni][ang>44],nei[ang>44]]); bad=cc[hi]; print('cells touching faces >44:',len(hi),'x range',bad[:,0].min(),bad[:,0].max(),'y',bad[:,1].min(),bad[:,1].max())
for f in ['U','p','nuTilda','nut','phi']:
    a,b=intern(B+'30000/'+f),intern(B+'40000/'+f)
    for j in range(a.shape[1]):
        e=abs(b[:,j]-a[:,j]); o=e.argsort()[::-1]; i=o[0]; loc=(cc[own[i]],cc[nei[i]]) if f=='phi' else cc[i]
        nm=f+('xyz'[j] if a.shape[1]==3 else ''); r=abs(a[:,j]).max()
        s='%-8s max|d|=%.3e  max|a|=%.3e ratio=%.2e  at %s  rms=%.2e'%(nm,e[i],r,e[i]/r,loc,np.sqrt((e**2).mean()))
        if f!='phi':
            dist=np.hypot(*(bad-cc[i]).T).min(); t=o[:100]; s+='  dist to nearest >44deg cell %.3f; top100 x[%.2f,%.2f] y[%.3f,%.3f]; top100 in >44 cells %d; max in >44 cells %.2e'%(dist,cc[t,0].min(),cc[t,0].max(),cc[t,1].min(),cc[t,1].max(),np.isin(t,hi).sum(),e[hi].max())
        print(s)
