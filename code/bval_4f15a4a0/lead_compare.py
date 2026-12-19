import json,sys,csv,numpy as np
D,P,G,out,crc=sys.argv[1:6]
R=[json.loads(l) for l in open(D+'/result1951370.log') if l[0]=='{'];R=[r for r in R if r['stage']=='pair']
h=json.load(open(P))['history'];m=h[-1][3]
assert len(R)==200 and all(r['converged'] for r in R)
F=sorted({r['frame'] for r in R});assert set(m)==set(F) and len(F)==20
fl={r['geometry_id']:int(r['floor_count']) for r in csv.DictReader(open(G)) if r['family']=='frame'}
v={(r['frame'],r['index']):(r['B0']['peak'],r['B0e']['peak'],m[r['frame']][r['index']]) for r in R}
t={f:np.median([v[f,i] for i in range(10)],axis=0) for f in F};A=np.array([t[f] for f in F]);V=np.array(list(v.values()))
main=np.median(A,axis=0);b=A[:,:2].min(1)
L=['# L26.33 验证组地震：线性基线与首次试跑网络的对照结果（作业 1951370）','',
'结论：验证组 20 框上，两条线性基线峰值误差约 %.1f%%，首次试跑的不分区网络（100 轮、种子 1、末轮）为 %.1f%%。'%(100*main[:2].min(),100*main[2]),'',
'| 指标 | B0 | B0e | M0 末轮 |','|---|---|---|---|',
'| 主指标（跨框中位） | %.2f%% | %.2f%% | %.2f%% |'%tuple(100*main),
'| 逐条中位 | %.2f%% | %.2f%% | %.2f%% |'%tuple(100*np.median(V,axis=0)),
'| 逐条 P90 | %.2f%% | %.2f%% | %.2f%% |'%tuple(100*np.percentile(V,90,axis=0)),'',
'M0 在 %d/20 框优于 B0，%d/20 框优于 B0e，%d/20 框优于两者中较好的一条。'%((A[:,2]<A[:,0]).sum(),(A[:,2]<A[:,1]).sum(),(A[:,2]<b).sum()),'',
'| 框架 | 层数 | B0 | B0e | M0 |','|---|---|---|---|---|']
L+=['| %s | %d | %.1f%% | %.1f%% | %.1f%% |'%(f,fl[f],*100*t[f]) for f in F]
L+=['','- 每格为该框 10 条地震的中位，单条误差为各层层间位移角峰值相对误差的层间中位。',
'- M0 用末轮，不用验证最佳轮，避免挑选。单种子，训练设置尚未冻结，数字只作参考，不是正式结果。',
'- 验证组层数 %d–%d，在训练范围 5–20 层内，不说明外推能力。'%(min(fl[f] for f in F),max(fl[f] for f in F)),
'- 数据：本项目自算的 OpenSeesPy 响应。','',crc+' → 已提取：'+out]
open(out,'x').write('\n'.join(L)+'\n');print('\n'.join(L))
