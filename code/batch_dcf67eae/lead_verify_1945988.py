import json,sys,os
from collections import defaultdict
B=sys.argv[1]
D=[json.loads(l) for l in open('/tmp/psd988.txt') if l[0]=='{']
G=[d for d in D if d['stage']=='spectrum_gate'];S=defaultdict(list)
for d in D:
  if d['stage']=='spectrum_sample':S[d['case']].append(d)
n=bad=mis=0;m=None;T=defaultdict(list)
for x in G:
  s=S[x['case']];assert len(s)==9
  for b,(k,v) in enumerate(zip(x['bands'],x['by_band_floor'])):
    for i,r in enumerate(v):
      n+=1;y=sum(q['by_band_floor'][b][i] for q in s)/9;mis+=abs(y-r)>1e-12
      bad+=not k['lower']<=r<=k['upper'];c=(min(r-k['lower'],k['upper']-r),x['case'],i+1,k['lo_hz'],r,k['lower'],k['upper']);m=min(m,c) if m else c
      T[(k['lo_hz'],k['hi_hz'],k['lower'],k['upper'])].append(r)
plan={l.split(',')[1] for l in open(B+'/release_9f053d8d.csv')}-{'cases'}
print(len(G),'same set',{x['case'] for x in G}==plan,n,'bad',bad,'mismatch',mis,m,D[-1])
if len(G)==33 and n and not bad and not mis:
  P=os.path.abspath(B+'/结果_33框谱门预检_20261213.md')
  with open(P,'x') as o:
    o.write('# L26.33 第 68 批起 33 框架风谱门预检结果（作业 1945988）\n\n结论：33 个训练框架、%d 项全部过门，无新增剔除。Lead 由 CRC 日志独立重算。\n\n| 频段 (Hz) | 项数 | 最小比 | 最大比 | 允许范围 |\n|---|---|---|---|---|\n'%n)
    for k,v in sorted(T.items()):o.write('| %g–%g | %d | %.4f | %.4f | %.4f–%.4f |\n'%(k[0],k[1],len(v),min(v),max(v),k[2],k[3]))
    o.write('\n- 比值 = 9 条合成风的频段功率平均 / 目标谱频段功率，逐层计算。数据：本项目合成风荷载。\n- 批次与许可见 release_9f053d8d.csv，240 框对账见 ledger240_9f053d8d_1204.csv。\n\n/groups/kareem/[用户]/L26_33_20261208/psd_9f053d8d → 已提取：'+P+'\n')
  print('OK',P)
