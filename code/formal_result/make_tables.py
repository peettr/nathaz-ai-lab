"""Read-only: build the judgement tables for the formal envcheck sample from FORMAL_20261130T121414.json (job 1843962).
Recomputes n / unresolved / censored counts and verdicts by card v4.2 + addendum 5 rules and checks them against the stored votes."""
import json,math,sys,hashlib,statistics as st,collections
F='FORMAL_20261130T121414.json';raw=open(F,'rb').read();assert hashlib.sha256(raw).hexdigest().startswith('9f95e099');r=json.loads(raw)
S3=json.load(open(sys.argv[1]))['params'];P=('MLCAPE','MUCAPE','SHEAR06','SRH01','SRH03');LS=('24h','48h','72h');ARM=('AI','GFS')
E=r['events'];coh={c:[k for k,e in E.items() if e['cohort']==c] for c in('main','secondary')};CN={'main':'主样本','secondary':'次样本'}
num=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
f=lambda x,d=3:(f'{x:.{d}f}' if num(x) else ('—' if x is None else str(x)))
def vote_h1(ds,e):
    k=[b-a for a,b in ds];u=sum(abs(x)<e for x in k);k=[x for x in k if abs(x)>=e];n=len(k);up=sum(x>0 for x in k);v='不判'
    if n>=3:
        if up>=math.ceil(2*n/3) and st.median(k)>0: v='符合预期'
        elif up<=n//3: v='不符合预期'
    return n,u,up,v
def vote_h2(ds,e):
    k=[a-b for a,b in ds];u=sum(abs(x)<e for x in k);k=[x for x in k if abs(x)>=e];n=len(k);pos=sum(x>0 for x in k);neg=sum(x<0 for x in k);t=math.ceil(2*n/3)
    return n,u,pos,neg,('不判' if n<3 else 'AI 较大' if pos>=t else 'AI 较小' if neg>=t else '相当')
def reason(v): return '缺值(None)' if v is None else str(v)
L=[f'# 体检正式样本判读表（程序生成；输入 {F} sha256 {hashlib.sha256(raw).hexdigest()}；第三节 e90 来自 SECTION3_20261130T100408.json）','',
 '- 判定规则：卡 v4.2 ⑤-2/⑤-3 + 补记 5；|差| < e90 记「分辨不出」，不进 n；删失（无参照、格数不足、参照近零、无合格探空）不进 n，按原因计数。ERA5 不涉及。',
 '- D = |X99_组 − X99_RAP| / |X99_RAP|，一律「参照偏向 GFS 组」；D_冰 = 参照 RH 在 0°C 以下按冰面 es 换算的并列读法，只报告。','',
 '## 0. 第三节分辨力（判定用的 e90）','| 参数 | e90a | e90r | 第三节判定 |','|---|---|---|---|']
L+=[f"| {p} | {f(S3[p]['e90a'],2)} | {f(S3[p]['e90r'],3)} | {S3[p]['verdict']} |" for p in P]
L+=['','## 1. 每事件每档的 D、D_冰、空间相关与探空点误差']
for c in coh:
    L+=['',f'### {CN[c]}','| 事件 | 组 | 档(实际 h) | 参数 | X99 组 | X99 RAP | D | D_冰 | Pearson | 点误差中位 | 探空数 |','|---|---|---|---|---|---|---|---|---|---|---|']
    for ev in coh[c]:
        for a in ARM:
            for l in LS:
                x=E[ev][a][l]
                for p in P: L.append(f"| {ev} | {a} | {l}({x['actual_lead_h']:.0f}) | {p} | {f(x['X99'][p],1)} | {f(x['X99_ref'][p],1)} | {f(x['D'][p])} | {f(x['D_ice'][p])} | {f(x['pearson'][p])} | {f(x['point_err'][p],2)} | {x['n_soundings'][p]} |")
mism=[];L+=['','## 2. H1（D(72) > D(24)），每组每参数']
for key,lab in(('D',''),('D_ice',' [冰面并列，不判定]')):
    for c in coh:
        L+=['',f'### {CN[c]}{lab}','| 组 | 参数 | 事件 | 删失(原因) | 分辨不出 | n | D72>D24 | 判定 | 与结果 JSON 一致 |','|---|---|---|---|---|---|---|---|---|']
        for a in ARM:
            for p in P:
                ok=[];cen=collections.Counter()
                for ev in coh[c]:
                    d24,d72=E[ev][a]['24h'][key][p],E[ev][a]['72h'][key][p]
                    if num(d24) and num(d72): ok.append((d24,d72))
                    else: cen[reason(d24 if not num(d24) else d72)]+=1
                n,u,up,v=vote_h1(ok,S3[p]['e90r']);sv=r['votes'][c]['H1'][f'{a} {p}'+(' [冰面并列]' if key=='D_ice' else '')]
                same=(sv['verdict'],sv['n'],sv['unresolved'])==(v,n,u);mism+=[] if same else [('H1',c,a,p,key)]
                L.append(f"| {a} | {p} | {len(coh[c])} | {sum(cen.values())} {dict(cen) or ''} | {u} | {n} | {up} | {v} | {'是' if same else '否'} |")
L+=['','## 3. H2（AI − GFS），每档每参数；点误差与 D 分开']
for key,lab,e9 in(('point_err','探空点误差','e90a'),('D','极值失真 D（参照偏向 GFS 组）','e90r'),('D_ice','极值失真 D_冰 [冰面并列，不判定]','e90r')):
    for c in coh:
        L+=['',f'### {CN[c]} · {lab}','| 档 | 参数 | 事件 | 删失(原因) | 分辨不出 | n | AI>GFS | AI<GFS | 判定 | 与结果 JSON 一致 |','|---|---|---|---|---|---|---|---|---|---|']
        for l in LS:
            for p in P:
                ok=[];cen=collections.Counter()
                for ev in coh[c]:
                    va,vg=E[ev]['AI'][l][key][p],E[ev]['GFS'][l][key][p]
                    if num(va) and num(vg): ok.append((va,vg))
                    else: cen[('无合格探空' if key=='point_err' and (va is None or vg is None) else reason(va if not num(va) else vg))]+=1
                n,u,pos,neg,v=vote_h2(ok,S3[p][e9]);sk=f'{p} {l} '+('点误差' if key=='point_err' else 'D'+(' [冰面并列]' if key=='D_ice' else ''))
                sv=r['votes'][c]['H2'][sk];same=(sv['verdict'],sv['n'],sv['unresolved'])==(v,n,u);mism+=[] if same else [('H2',c,l,p,key)]
                L.append(f"| {l} | {p} | {len(coh[c])} | {sum(cen.values())} {dict(cen) or ''} | {u} | {n} | {pos} | {neg} | {v} | {'是' if same else '否'} |")
L+=['','## 4. 删失与参照覆盖（按原因）','| 事件 | 驱动文件状态 | 列删失(驱动) | 参照列状态 | 参照最低覆盖率 | 探空站判定 |','|---|---|---|---|---|---|']
for ev,e in E.items():
    fs=collections.Counter(e[a][l]['status'] for a in ARM for l in LS);cc=collections.Counter()
    for a in ARM:
        for l in LS: cc.update(e[a][l].get('column_censor',{}))
    L.append(f"| {ev} | {dict(fs)} | {dict(cc) or '无'} | {e.get('ref_censor','无参照')} | {f(e.get('ref_min_cov'))} | {dict(collections.Counter(r['side']['snd'][ev].values()))} |")
L+=['','## 5. 冰面并列读法使判定不同的项',f"- 主样本：{r['votes']['main']['ice_differs'] or '无'}；次样本：{r['votes']['secondary']['ice_differs'] or '无'}",
    '','## 6. 复算核对',f'- 本脚本按卡规则独立复算的判定、n、分辨不出，与结果 JSON 中 votes 不一致的项：{mism or "无"}']
open('判读表_正式样本_20261130.md','w').write('\n'.join(L)+'\n');print('mismatch',mism)
