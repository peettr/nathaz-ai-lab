import json,sys,numpy as np
from collections import defaultdict
R=[r for r in map(json.loads,open(sys.argv[1])) if r['stage']=='record'];out=sys.argv[2]
assert len(R)==1060 and len({(r['frame'],r['kind'],r['index']) for r in R})==1060
q=lambda v:(np.median(v),np.percentile(v,90))
L=['# L26.33 B0 线性模型在已接收训练框架上的误差分布（结果，作业 1946295）','',
'结论：B0 在强非线性档误差明显，地震峰值误差中位 11.6%，风 14.9%；学习类模型有改进空间。弹性档已很准。','',
'| 荷载 | 分档 | 条数 | 框架数 | 时程误差 中位/P90 | 去均值时程 中位/P90 | 峰值误差 中位/P90 |','|---|---|---|---|---|---|---|']
for k in ('EQ','WIND'):
  sel=[(g,[r for r in R if r['kind']==k and r['grade']==g]) for g in ('elastic','moderate','strong')]
  sel+=[('strong·'+s,[r for r in R if r['kind']==k and r['grade']=='strong' and r['strong_source']==s]) for s in ('mu','alpha_only')]+[('all',[r for r in R if r['kind']==k])]
  for g,v in sel:
    if not v:continue
    a=[q([r[m] for r in v]) for m in ('rel','centered','peak')]
    L.append(f"| {k} | {g} | {len(v)} | {len({r['frame'] for r in v})} | "+' | '.join('%.3f / %.3f'%x for x in a)+' |')
L+=['','按框架（每框先取中位，再看 53 框的分布）：','','| 荷载 | 峰值误差 P10 / 中位 / P90 | >5% 的框架 | >10% 的框架 |','|---|---|---|---|']
for k in ('EQ','WIND'):
  d=defaultdict(list)
  for r in R:
    if r['kind']==k:d[r['frame']].append(r['peak'])
  m=np.array([np.median(v) for v in d.values()]);L.append('| %s | %.3f / %.3f / %.3f | %d/%d | %d/%d |'%(k,*np.percentile(m,[10,50,90]),(m>.05).sum(),len(m),(m>.1).sum(),len(m)))
for k in ('WIND','EQ'):
  v=[r for r in R if r['kind']==k];a=np.array([r['alpha'] for r in v]);p=np.array([r['peak'] for r in v]);rk=lambda x:np.argsort(np.argsort(x));L.append('\n%s：峰值误差与阻尼指数 alpha 的秩相关 %.2f。'%(k,np.corrcoef(rk(a),rk(p))[0,1]))
L+=['','- 定义：时程误差 = ‖B0−参考‖/‖参考‖（层间位移角，全层全时）；峰值误差 = 各层峰值相对误差的层间中位。',
'- 风全部基本弹性（mu<1），强档都由阻尼指数小造成。B0 把非线性阻尼器按固定参考速度 0.05 线性化，风下实际速度可能差很远，所以风的误差里有一部分可能只是线性化太粗，待等效线性化对照。',
'- 范围：已接收的 53 个训练框架，不含验证组和两个留出组。数据：本项目自算的 OpenSeesPy 响应。','',
'/groups/kareem/[用户]/L26_33_20261208/b0v2_24b12a11 → 已提取：'+out]
open(out,'x').write('\n'.join(L)+'\n');print('\n'.join(L))
