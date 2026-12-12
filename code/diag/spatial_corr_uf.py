"""L26.21 第四档补充诊断（非预注册）：细(765,606)与超细(1,481,653)档梯度密度在建筑周围盒的空间相关；方法同 meshconv/diag/spatial_corr_v3.py。
超细档梯度按本次运行 perm.npy.gz（serial_index=perm[global_index]）转串行序；C/V 取自本次 geometry.tar.gz 的 0/C、0/V。"""
import sys,gzip,io,json,tarfile,re,numpy as np,os
from scipy.spatial import cKDTree
from scipy.stats import pearsonr,spearmanr
H=os.path.dirname(os.path.abspath(__file__)); M=H+'/../../meshconv'; R=H+'/../returned_3780814/returned'
def npy(p): return np.load(io.BytesIO(gzip.open(p).read()))
def ser(g,p): s=np.empty_like(g); s[p]=g; return s
def foam(txt,vec):
    m=re.search(r'internalField\s+nonuniform\s+List<\w+>\s*(\d+)\s*\(',txt); n=int(m.group(1)); body=txt[m.end():]
    if vec:
        a=np.array(re.findall(r'\(([^()]+)\)',body[:n*80])[:n],dtype=object); return np.array([list(map(float,x.split())) for x in a])
    return np.array(body.split(None,n)[:n],dtype=float)
tf=tarfile.open(R+'/geometry.tar.gz')
Cu=foam(tf.extractfile('0/C').read().decode(),True); Vu=foam(tf.extractfile('0/V').read().decode(),False)
gu=ser(npy(R+'/meshconv_gradient.npy.gz').ravel(),npy(R+'/perm.npy.gz').ravel())
gf=ser(npy(M+'/diag/fine_gradient_final.npy.gz').ravel(),npy(M+'/perm/returned/output/fine/fine_perm.npy.gz').ravel())
Cf=npy(M+'/geom/returned/fine_centres.npy.gz'); Vf=npy(M+'/geom/returned/fine_volumes.npy.gz').ravel()
assert len(gu)==len(Cu)==len(Vu) and len(gf)==len(Cf)==len(Vf)
d=0.5; xs=np.arange(-16+d/2,16,d); zs=np.arange(d/2,16,d)
X,Y,Z=np.meshgrid(xs,xs,zs,indexing='ij'); P=np.c_[X.ravel(),Y.ravel(),Z.ravel()]
P=P[~((np.abs(P[:,0])<8)&(np.abs(P[:,1])<8)&(P[:,2]<8))]
out={}; rho={}
for k,(g,C,V) in {'细':(gf,Cf,Vf),'超细':(gu,Cu,Vu)}.items():
    rho[k]=(g/V)[cKDTree(C).query(P)[1]]
    inb=(np.abs(C[:,0])<=16)&(np.abs(C[:,1])<=16)&(C[:,2]>=0)&(C[:,2]<=16)
    v3=(C[:,0]>=8)&(C[:,0]<=48)&(np.abs(C[:,1])<=12)&(C[:,2]>=0)&(C[:,2]<=12)
    out[k]=dict(n=len(g),v1=float(g.sum()),v2=float(g[inb].sum()),v3=float(g[v3].sum()),cancel_all=float(abs(g.sum())/np.abs(g).sum()),cancel_v2=float(abs(g[inb].sum())/np.abs(g[inb]).sum()),sum_abs=float(np.abs(g).sum()))
a,b=rho['细'],rho['超细']
def top(r): k=int(np.ceil(0.05*len(r))); return set(np.argsort(-np.abs(r))[:k])
ta,tb=top(a),top(b); it=ta&tb
out['pearson']=float(pearsonr(a,b)[0]); out['spearman']=float(spearmanr(a,b)[0]); out['top5_jaccard']=len(it)/len(ta|tb)
out['top5_sign_agree']=float(np.mean(np.sign(a[list(it)])==np.sign(b[list(it)])))
out['rel_change_uf_den']={k:abs(out['超细'][k]-out['细'][k])/abs(out['超细'][k]) for k in ('v1','v2','v3')}
json.dump(out,open(H+'/spatial_corr_uf_numbers.json','w'),ensure_ascii=False,indent=1); print(json.dumps(out,ensure_ascii=False,indent=1))
