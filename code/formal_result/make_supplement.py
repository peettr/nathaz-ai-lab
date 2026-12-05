"""Read-only: 《判读表补充》 for the formal envcheck sample, per ruling 862a72a4 items 1, 2, 7, 8, 9, 11 (12 = evidence files, listed).
Inputs: FORMAL_20261130T121414.json, SECTION3_20261130T100408.json, and the per-station JSON (argv[1]). Does not change any verdict."""
import json,math,sys,hashlib,statistics as stt,collections
H=lambda p:hashlib.sha256(open(p,'rb').read()).hexdigest()
FN='FORMAL_20261130T121414.json';S3N='SECTION3_20261130T100408.json';SN=sys.argv[1]
r=json.load(open(FN));s3=json.load(open(S3N));sj=json.load(open(SN));E=r['events']
assert H(FN).startswith('9f95e099') and H(S3N).startswith('1b435d2e')
P=('MLCAPE','MUCAPE','SHEAR06','SRH01','SRH03');LS=('24h','48h','72h');ARM=('AI','GFS');NZ=dict(MLCAPE=100.,MUCAPE=100.,SHEAR06=5.,SRH01=25.,SRH03=25.)
coh={c:[k for k,e in E.items() if e['cohort']==c] for c in('main','secondary')};CN={'main':'主样本','secondary':'次样本'}
num=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
f=lambda x,d=3:(f'{x:.{d}f}' if num(x) else ('—' if x is None else str(x)))
def h1(ds,e):
    k=[b-a for a,b in ds];u=sum(abs(x)<e for x in k);k=[x for x in k if abs(x)>=e];n=len(k);up=sum(x>0 for x in k);v='不判'
    if n>=3:
        if up>=math.ceil(2*n/3) and stt.median(k)>0: v='符合预期'
        elif up<=n//3: v='不符合预期'
    return dict(n=n,u=u,pos=up,neg=n-up,v=v)
def h2(ds,e):
    k=[a-b for a,b in ds];u=sum(abs(x)<e for x in k);k=[x for x in k if abs(x)>=e];n=len(k);pos=sum(x>0 for x in k);neg=sum(x<0 for x in k);t=math.ceil(2*n/3)
    return dict(n=n,u=u,pos=pos,neg=neg,v=('不判' if n<3 else 'AI 较大' if pos>=t else 'AI 较小' if neg>=t else '相当'))
L=[f'# 判读表补充 · 体检正式样本（程序生成，不改原判读表与任何判定；裁决 862a72a4 第 1、2、7、8、9、11、12 条）','',
   f'- 输入：{FN} sha256 {H(FN)}；{S3N} sha256 {H(S3N)}；{SN} sha256 {H(SN)}','- 生成脚本：make_supplement.py（sha 见交回）','']
# 1
L+=['## 1. bad_cells（场级检查剔除的评估格；第 4 节原表漏报）','| 事件 | 组 | 档 | bad_cells |','|---|---|---|---|']
bc=[(ev,a,l,E[ev][a][l].get('bad_cells',0)) for ev in E for a in ARM for l in LS];L+=[f'| {ev} | {a} | {l} | {b} |' for ev,a,l,b in bc if b]
L+=[f'- 66 个文件中 bad_cells>0 的：{sum(1 for x in bc if x[3])} 个，其余为 0。结果 JSON 只记了剔除格数，没有细分是场级规则 ②/③/④ 中哪一条触发。','']
# 2
L+=['## 2. 参照列热力状态（原表「参照列状态」更名）','| 事件 | 参照列热力状态 | 参照最低覆盖率 |','|---|---|---|']
L+=[f"| {ev} | {E[ev].get('ref_censor','无参照')} | {f(E[ev].get('ref_min_cov'))} |" for ev in E]
L+=['- 只统计了热力状态（status.thermo）；风的删失状态（status.wind）当时没有写进结果 JSON，无法补报。','']
# 7a Pearson
L+=['## 3. 空间分布：评估框内对 RAP 的 Pearson 相关（只报告、不判）']
for c in coh:
    L+=['',f'### {CN[c]}','| 参数 | 组 | 档 | 事件数 | 中位 | 最小 | 最大 |','|---|---|---|---|---|---|---|']
    for p in P:
        for a in ARM:
            for l in LS:
                v=[E[ev][a][l]['pearson'][p] for ev in coh[c] if num(E[ev][a][l]['pearson'][p])]
                L.append(f"| {p} | {a} | {l} | {len(v)} | {f(stt.median(v)) if v else '—'} | {f(min(v)) if v else '—'} | {f(max(v)) if v else '—'} |")
# 7b monotonic
L+=['','## 4. 48 h 单调性（卡 ⑤-2：48 h 只报告）','- 单调 = D(24) < D(48) < D(72)（严格）；只列三档 D 都是数值的事件。']
for c in coh:
    L+=['',f'### {CN[c]}','| 组 | 参数 | 单调事件/有效事件 | 非单调事件 |','|---|---|---|---|']
    for a in ARM:
        for p in P:
            ok=[];bad=[]
            for ev in coh[c]:
                d=[E[ev][a][l]['D'][p] for l in LS]
                if all(num(x) for x in d): (ok if d[0]<d[1]<d[2] else bad).append(ev)
            L.append(f"| {a} | {p} | {len(ok)}/{len(ok)+len(bad)} | {'、'.join(bad) or '无'} |")
# 7c e90
L+=['','## 5. 第三节分辨力 e90：定义式与 n',
    '- 对每条合格探空 i：X_full,i = 原分辨率探空直接算；X_31,i = 先插到 31 层再算（同一段代码）。',
    '- e90a = 第 90 百分位{|X_31,i − X_full,i|}，i 取两者都有限的探空（n_pairs）。',
    '- e90r = 第 90 百分位{|X_31,i − X_full,i| / |X_full,i|}，i 另须 |X_full,i| ≥ 近零界（CAPE 100 J/kg，切变 5 m/s，SRH 25 m²/s²）（n_rel）。',
    '- 判定用法：H1 |D72−D24| < e90r、H2-D |D_AI−D_GFS| < e90r、H2 点误差 |AI−GFS| < e90a 记「分辨不出」。',
    '- 有符号近零读法（裁决第 6 条）：把条件改为 X_full,i ≥ 近零界（负 SRH 一律剔除），重算 e90r；只报告。','',
    '| 参数 | n_pairs | 删失 | e90a | n_rel（abs） | e90r（abs，判定用） | n_rel（有符号） | e90r（有符号） |','|---|---|---|---|---|---|---|---|']
sg={}
for p in P:
    rel=[abs(x['l31'][p]-x['full'][p])/abs(x['full'][p]) for x in s3['rows'] if x.get('l31') and num(x['full'][p]) and num(x['l31'][p]) and x['full'][p]>=NZ[p]]
    q=s3['params'][p];sg[p]=float(__import__('numpy').percentile(rel,90))
    L.append(f"| {p} | {q['n_pairs']} | {q['censored']} | {f(q['e90a'],2)} | {q['n_rel']} | {f(q['e90r'])} | {len(rel)} | {f(sg[p])} |")
chg=[]
for c in coh:
    for key in('D',):
        for a in ARM:
            for p in P:
                ds=[(E[ev][a]['24h'][key][p],E[ev][a]['72h'][key][p]) for ev in coh[c]];ds=[x for x in ds if num(x[0]) and num(x[1])]
                x,y=h1(ds,s3['params'][p]['e90r']),h1(ds,sg[p])
                if (x['v'],x['n'])!=(y['v'],y['n']): chg.append(('H1',c,a,p))
        for l in LS:
            for p in P:
                ds=[(E[ev]['AI'][l]['D'][p],E[ev]['GFS'][l]['D'][p]) for ev in coh[c]];ds=[x for x in ds if num(x[0]) and num(x[1])]
                x,y=h2(ds,s3['params'][p]['e90r']),h2(ds,sg[p])
                if (x['v'],x['n'])!=(y['v'],y['n']): chg.append(('H2-D',c,l,p))
L+=[f'- 用有符号 e90r 重算全部 H1（20 项）与 H2-D（30 项）：判定或 n 改变的项 = {chg or "无"}。点误差用 e90a，不受影响。','']
# 7d not executed
L+=['## 6. 卡里写了「只报告/并列」但这次没有执行的项',
 '| 项 | 卡里出处 | 这次为什么没做 |','|---|---|---|',
 '| 探空原始分辨率下的参数另列一列 | 卡 ③ 参照一 | 正式运行器只按 to31 路径算探空（补记 5 未要求原分辨率列）；第三节已有同批探空两种分辨率的差（即 e90），但正式样本事件的原分辨率列没有输出 |',
 '| Bunkers 梯形权重（敏感性） | v4 定义表「同上·假设」 | 判定器 envcheck_v4.py 只实现主定义；正式运行不改判定器 |',
 '| Bunkers 气压加权式（并列） | v4 定义表「同上·并列」 | 同上 |',
 '| SRH 正贡献另列 | v4 定义表 SRH 行 | 判定器只输出带符号净值 |',
 '| CAPE：LFC 到 EL 含负段的净值（敏感性） | v4 定义表「CAPE·假设」 | 判定器只输出全部正浮力段之和 |',
 '| ERA5 并列读法 | 卡 ③ | 没有下载 ERA5；不作判据 |',
 '- 冰面并列读法只改 RAP 的比湿，探空点误差不读 RAP，所以点误差两种读法逐位相同；原判读表的冰面对照只对 D 有意义。','']
# 8 split votes, cohorts separately
L+=['## 7. 分票：H1、H2 每项的 AI>GFS / AI<GFS / 分辨不出 / 删失（主、次样本分开）']
for c in coh:
    L+=['',f'### {CN[c]} · H1','| 组 | 参数 | D72>D24 | D72<D24 | 分辨不出 | 删失 | n | 判定 |','|---|---|---|---|---|---|---|---|']
    for a in ARM:
        for p in P:
            ds=[(E[ev][a]['24h']['D'][p],E[ev][a]['72h']['D'][p]) for ev in coh[c]];ok=[x for x in ds if num(x[0]) and num(x[1])];x=h1(ok,s3['params'][p]['e90r'])
            L.append(f"| {a} | {p} | {x['pos']} | {x['neg']} | {x['u']} | {len(ds)-len(ok)} | {x['n']} | {x['v']} |")
    for key,lab,e9 in(('point_err','探空点误差','e90a'),('D','极值失真 D（参照偏向 GFS 组）','e90r')):
        L+=['',f'### {CN[c]} · H2 {lab}','| 档 | 参数 | AI>GFS | AI<GFS | 分辨不出 | 删失 | n | 判定 |','|---|---|---|---|---|---|---|---|']
        for l in LS:
            for p in P:
                ds=[(E[ev]['AI'][l][key][p],E[ev]['GFS'][l][key][p]) for ev in coh[c]];ok=[x for x in ds if num(x[0]) and num(x[1])];x=h2(ok,s3['params'][p][e9])
                L.append(f"| {l} | {p} | {x['pos']} | {x['neg']} | {x['u']} | {len(ds)-len(ok)} | {x['n']} | {x['v']} |")
    if c=='main': pass
pe={c:collections.Counter(h2([(E[ev]['AI'][l]['point_err'][p],E[ev]['GFS'][l]['point_err'][p]) for ev in coh[c] if num(E[ev]['AI'][l]['point_err'][p]) and num(E[ev]['GFS'][l]['point_err'][p])],s3['params'][p]['e90a'])['v'] for l in LS for p in P) for c in coh}
L+=['',f"- 点误差判定计数：主样本 {dict(pe['main'])}；次样本 {dict(pe['secondary'])}。","- 「相当」= n≥3 但两个方向都不到 ⌈2n/3⌉，不等于两组等价。",'']
# 9 + 11 station JSON
rows=sj['rows'];med=sj['medians'];V=sj['votes']
L+=['## 8. 逐站点误差（只报告；两种选站读法）',
 '- 读法 a（正式运行的实现）：探空站的最近 0.25° 格点本身在评估框内（且非 bad_cells）才用。',
 '- 读法 b（补记 5 第 5 条字面「框内最近格点」）：取评估框内（非 bad_cells）离探空站最近的格点。',
 f"- 读法 a 逐站重算的中位数与正式结果 JSON 的 point_err 逐位比对：不一致 {len(sj['reading_a_vs_formal_mismatch'])} 处。",'',
 '### 两种读法的探空站差异','| 事件 | 只在读法 b 用到的站（距最近框内格点 km） |','|---|---|']
for ev in E:
    a={x['station'] for x in rows if x['event']==ev and x['reading']=='a' and x.get('cell')};b={x['station']:x['dist_km'] for x in rows if x['event']==ev and x['reading']=='b' and x.get('cell')}
    d={k:v for k,v in b.items() if k not in a}
    if d: L.append(f"| {ev} | {'；'.join(f'{k}（{v:.0f}）' for k,v in d.items())} |")
L+=['','### H2 点误差：两种读法的判定对照（只报告；读法 a = 正式判定）','| 样本 | 档 | 参数 | 读法 a：判定 n/分辨不出 | 读法 b：判定 n/分辨不出 | 是否不同 |','|---|---|---|---|---|---|']
diff=0
for c in coh:
    for l in LS:
        for p in P:
            x,y=V[f'a|{c}|{l}|{p}'],V[f'b|{c}|{l}|{p}'];dd=x['verdict']!=y['verdict'];diff+=dd
            L.append(f"| {CN[c]} | {l} | {p} | {x['verdict']} {x['n']}/{x['unresolved']} | {y['verdict']} {y['n']}/{y['unresolved']} | {'是' if dd else ''} |")
fa=sum(V[f'a|{c}|{l}|{p}']['verdict']!=r['votes'][c]['H2'][f'{p} {l} 点误差']['verdict'] for c in coh for l in LS for p in P)
L+=[f'- 读法 b 与读法 a 判定不同的项：{diff} 项。读法 a 的票与正式结果 JSON 不一致：{fa} 项。','']
# 11 identical values
L+=['## 9. 逐位相同的点误差值的来源','| 参数 | 值 | 出现在（事件 组 档） | 取中位的站 | 该站模式值（各处） | 该站探空值 |','|---|---|---|---|---|---|']
g=collections.defaultdict(list)
for ev in E:
    for a in ARM:
        for l in LS:
            for p in P:
                v=E[ev][a][l]['point_err'][p]
                if v is not None: g[(p,v)].append((ev,a,l))
for (p,v),mem in g.items():
    if len(mem)<2: continue
    st=set();mv=[];sv=set()
    for ev,a,l in mem:
        for x in rows:
            if x['event']==ev and x['arm']==a and x['lead']==l and x['reading']=='a' and x.get('cell') and x['abs_err'].get(p)==v:
                st.add(x['station']);mv.append(f"{a}{l}:{x['model'][p]:.3f}");sv.add(f"{x['sounding'][p]:.3f}")
    L.append(f"| {p} | {v:.6f} | {'、'.join(f'{e} {a} {l}' for e,a,l in mem)} | {'、'.join(sorted(st)) or '未找到'} | {'；'.join(mv)} | {'、'.join(sorted(sv))} |")
L+=['- 判读：若「该站模式值」各处都是 0，则相同值 = |0 − 探空值| = 探空值本身，来自模式在该站 CAPE 为 0，不是串档或零填（模式值 0 是 envcheck_v4 对无正浮力气块的正常输出）；若模式值不为 0 而相同，另报。','',
 '## 10. 只跑一次的证据（已复制到 formal_result/once_evidence/）',
 '- FORMAL_RAN.lock（内容 2026-11-30T10:43:03.782989，CRC mtime 10:43:03）、r234c_envformal.o1843962（唯一一个 .o）、FORMAL_JOB.exit（0）、ATTEMPTS.log（正式运行脚本不写 ATTEMPTS，该文件最后一段是 10:12 的测试，没有正式运行段——这本身说明正式运行之外没有别的尝试记在其中；正式运行只有作业 1843962 一次）。','']
open('判读表补充_正式样本_20261130.md','x').write('\n'.join(L)+'\n');print('ice-signed changes',chg,'readb diff',diff,'a-vs-formal',fa)
