import re,glob,os
B='/groups/kareem/[用户]/R50_2_v2_S0b_20261129/'
for c in ['n11b_r3/cases/K4_rough','n11d/cases/K4_rough','n11d/cases/K4_rough_fine','n11c/cases/E1','n11c/cases/E2','n11e/cases/K4p_N40','n11e/cases/K4p_N80','n11e/cases/K4p_N160','n11e/cases/K4p_N320','s0c_g0/cases/medium_C1','s0c_g0/cases/fine_C1','s0c_g0c2/cases/medium_C2','s0c_g0c2/cases/fine_C2']:
    fs=[f for f in glob.glob(B+c+'/*/U')+glob.glob(B+c+'/processor*/*/U') if f.split('/')[-2] not in('0','0.orig')]
    if not fs: print(c,'no U');continue
    T=max(float(f.split('/')[-2]) for f in fs if re.fullmatch(r'[\d.]+',f.split('/')[-2])); fs=[f for f in fs if re.fullmatch(r'[\d.]+',f.split('/')[-2]) and float(f.split('/')[-2])==T]
    mx=[0,0,0];ok=1
    for f in fs:
        if b'format      binary' in open(f,'rb').read(600): ok=0;break
        t=open(f).read();t=t[t.index('internalField'):t.index('boundaryField')]
        for r in re.finditer(r'^\(([^()\s]+) ([^()\s]+) ([^()\s]+)\)',t,re.M):
            for j in range(3):
                v=abs(float(r[j+1])); mx[j]=v if v>mx[j] else mx[j]
    print(c,'T',T,'files',len(fs),'max|U|xyz','%.2e %.2e %.2e'%tuple(mx) if ok else 'binary')
