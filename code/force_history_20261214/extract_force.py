# 只读：从已读过的八份 read1.tar 取 forceCoeffs1，插值到 0.05 间隔，输出到 stdout（csv）
import tarfile,sys,io
import numpy as np
R='/groups/kareem/[用户]/R50_1_w2_prod_20261203/'
A={'C1_r1':'C1_rep/r1','C1_r2':'C1_rep/r2','C2_r1':'C2/r1','C2_r2':'C2/r2','A3_r1':'A3_rep/r1_v3','A3_r2':'A3_rep/r2_v3','A4_r1':'A4/r1_v4','A4_r2':'A4/r2_v4'}
for k,p in A.items():
    with tarfile.open(R+p+'/read1.tar') as t:
        ms=[m for m in t.getmembers() if 'forceCoeffs1' in m.name and m.name.endswith('coefficient.dat')]
        assert len(ms)==1,(k,[m.name for m in ms])
        raw=t.extractfile(ms[0]).read().decode().splitlines()
    head=[l for l in raw if l.startswith('#')][-1].lstrip('#').split()
    d=np.array([[float(x) for x in l.split()] for l in raw if l and not l.startswith('#')])
    i,j=head.index('Cd'),head.index('Cl')
    tt=np.arange(d[0,0],d[-1,0],0.05)
    print('#',k,p,'n',len(d),'t',d[0,0],d[-1,0],'cols',i,j)
    for a,b,c in zip(tt,np.interp(tt,d[:,0],d[:,i]),np.interp(tt,d[:,0],d[:,j])): print('%s,%.5f,%.5f,%.5f'%(k,a,b,c))
