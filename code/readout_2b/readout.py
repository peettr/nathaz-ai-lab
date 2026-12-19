# 只重读 calib_1b_r2 已有 50 场（同目标 GBM/MLP）的关2b 组 rho；不训练、不生成新场、不读 Cp。
# 口径甲：27 组整组去掉没有任何可计分对的组（其余组仍用全部对）。口径乙：再逐对逐区去掉两端任一无测点的点。
import numpy as np, itertools, csv
from scipy.stats import rankdata
F=[dict(np.load(f'../../v10/calib_1b_r2/batch/field{i:02d}.npz')) for i in range(50)]
R=[r for r in csv.DictReader(open('../precheck/geometry_manifest.tsv'),delimiter='\t') if r['layout']!='edge']
Z={(float(r['H/B']),int(r['L/B']),int(r['slope_deg'])):{z for z in range(9) if int(r[f'z{z}'])>0} for r in R}
S={(0.5,1,5),(0.5,2,10),(0.5,3,15),(1.0,1,10),(1.0,2,15),(1.0,3,5)}
import ast,re
t=open('../../v10/freeze_v10.py').read(); ns={}
exec('from itertools import product,combinations\n'+''.join(l+'\n' for l in t.split('\n') if re.match(r'(SEALED|DEV|GEOM\w*|ALL\w*)\s*=',l)),ns)
DEV=[tuple(map(float,g)) for g in ns['DEV']]; assert set(DEV)=={tuple(map(float,g)) for g in Z}-{tuple(map(float,g)) for g in S}
Z={tuple(map(float,k)):v for k,v in Z.items()}
P=[(p,l,h) for l,h in itertools.combinations(DEV,2) for p in range(3) if [i for i in range(3) if l[i]!=h[i]]==[p]]
ax=np.repeat([p for p,_,_ in P],5); dx=np.repeat([h[p]-l[p] for p,l,h in P],5)
assert len(P)==15 and all(np.array_equal(f['axis'],ax) and np.allclose(abs(f['dx']),abs(dx)) for f in F)
M=np.array([[z in Z[l]&Z[h] for z in range(9)] for _,l,h in P]).repeat(5,0)
th=F[0]['theta']; N=['H/B','L/B','坡度']
def rho(a,b):
    if len(a)<3 or not np.ptp(a) or not np.ptp(b): return np.nan
    return np.corrcoef(rankdata(a),rankdata(b))[0,1]
out=[];rows=[]
for name,keep in [('5风向',th>-1)]+[(f'去{a:g}°',th!=a) for a in sorted(set(th))]:
    for k in ['27组(双坡原读法)','甲','乙']:
        C=[];U=[];worst={}
        ns_=set()
        for f in F:
            c=u=0
            for p in range(3):
                for z in range(9):
                    m=(ax==p)&keep
                    if k!='27组(双坡原读法)' and not M[m,z].any(): continue
                    if k=='乙': m=m&M[:,z]
                    ns_.add((p,z,int(m.sum())))
                    r=rho(f['gbm'][0][m,z],f['mlp'][0][m,z])
                    if np.isnan(r): u+=1
                    elif r<.7: c+=1; worst[(p,z)]=worst.get((p,z),0)+1
            C.append(c);U.append(u)
        C=np.array(C); top=sorted(worst.items(),key=lambda x:-x[1])[:3]
        rows.append([name,k,len(ns_),min(n for *_,n in ns_),int((C==0).sum()),int((C<=1).sum()),int((C<=2).sum()),int((C<=3).sum()),int(np.percentile(C,90,interpolation='lower')),int(C.max()),int(max(U)),'；'.join(f'{N[p]}区{z}:{v}' for (p,z),v in top)])
h=['风向套','口径','组数','每组最少点数','全过场/50','未过≤1','≤2','≤3','第90百分位(下取)','最多未过组','最多无定义组','最常未过的组(场数)']
with open('readout_2b.tsv','w') as g:
    for r in [h]+rows: g.write('\t'.join(map(str,r))+'\n'); print('\t'.join(map(str,r)))
