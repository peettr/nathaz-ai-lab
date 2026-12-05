"""S3a-T 审查 ad251bcf 补充检验（不改判据，只作敏感性/描述）。用法: python3 -I s3a_tail_sens_r5.py <r5_dir> <out.json>
A 估计器合成自检；B 重抽样种子噪声；C 按站聚类重抽样；D 去掉选取定义块（G≥50 kt）；E 去掉每窗最大阵风块±3 块；
F 两层 ξ 差 ξ(10–15)−ξ(≥20) 的联合窗重抽样区间。阈值 90%/95%，500 次。"""
import sys,json,warnings,numpy as np
from scipy.stats import genpareto
warnings.filterwarnings('ignore')
ns={};exec(compile(open(__file__.rsplit('/',1)[0]+'/s3a_v2_analyze.py').read().split('out={}')[0].replace('TSD,SYD,OUT=sys.argv[1:4]','TSD,SYD,OUT=None,None,None'),'defs','exec'),ns)
B=500
def xi(a,q):
    u=np.quantile(a,q);y=a[a>u]-u;return float(genpareto.fit(y,floc=0)[0]),int(len(y))
def ci(b):return [float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
out={}
# A
r=np.random.default_rng(123);A={}
for c in (0.3,0.0,-0.2):
    y=genpareto.rvs(c,scale=0.3,size=320,random_state=r);A[str(c)]=float(genpareto.fit(y,floc=0)[0])
out['A_synthetic_n320']=A
W,why=ns['windows'](sys.argv[1],'TS');out['windows']=len(W)
def per(W,lo,hi,mask=None):
    P=[]
    for n,s,g in W:
        U,G=ns['blocks'](s,g,10);m=np.isfinite(U)&np.isfinite(G)&(U>=lo)&(U<hi)
        if mask=='G50':m&=~(G>=50)
        if mask=='evt' and np.isfinite(G).any():
            k=int(np.nanargmax(G));z=np.zeros(len(G),bool);z[max(0,k-3):k+4]=True;m&=~z
        P.append(G[m]/U[m])
    return P
L=dict(low=(10,15),high=(20,np.inf))
def run(P,q,rng,groups=None):
    a=np.concatenate(P);x,ne=xi(a,q);b=[]
    for _ in range(B):
        if groups is None:idx=rng.integers(0,len(P),len(P))
        else:
            ks=list(groups);pick=rng.integers(0,len(ks),len(ks));idx=[i for k in pick for i in groups[ks[k]]]
        b.append(xi(np.concatenate([P[i] for i in idx]),q)[0])
    return dict(n_exc=ne,xi=x,ci=ci(b))
st={}
for i,(n,s,g) in enumerate(W):st.setdefault(n.rsplit('_',1)[1][:-4],[]).append(i)
out['n_stations']=len(st);out['max_windows_per_station']=max(len(v) for v in st.values())
for tag,mask,seed,grp in (('B_seed1',None,1,None),('B_seed2',None,2,None),('C_station',None,0,st),
                          ('D_noG50',"G50",0,None),('E_noEventBlock',"evt",0,None)):
    o={}
    for lab,(lo,hi) in L.items():
        P=per(W,lo,hi,mask);o[lab]={str(q):run(P,q,np.random.default_rng(seed),grp) for q in (.9,.95)}
    o['crit_90']=dict(a=o['low']['0.9']['ci'][0]>0,b=o['high']['0.9']['ci'][1]<=0.05)
    out[tag]=o;print(tag,json.dumps(o),flush=True)
# F
Pl=per(W,10,15);Ph=per(W,20,np.inf);rng=np.random.default_rng(0);F={}
for q in (.9,.95):
    d0=xi(np.concatenate(Pl),q)[0]-xi(np.concatenate(Ph),q)[0];b=[]
    for _ in range(B):
        idx=rng.integers(0,len(W),len(W))
        b.append(xi(np.concatenate([Pl[i] for i in idx]),q)[0]-xi(np.concatenate([Ph[i] for i in idx]),q)[0])
    F[str(q)]=dict(dxi=d0,ci=ci(b))
out['F_diff_low_minus_high']=F;print('F',F)
json.dump(out,open(sys.argv[2],'w'),indent=1)
