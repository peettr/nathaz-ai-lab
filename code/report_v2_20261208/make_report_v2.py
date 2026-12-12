"""L26.24 CRC 图文报告 v2：表与图（只用本地小文件；meta 为 12-08 只读取自 CRC 的 60 个 meta.json）"""
import csv, json, statistics as st, os, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
H=os.path.dirname(os.path.abspath(__file__)); L=os.path.dirname(H)
OUT=sys.argv[1]
meta=json.load(open(f'{H}/meta_60_readonly.json'))
rows=[]
for r in csv.DictReader(open(f'{L}/q1_residuals_v2.csv')):
    rows.append(dict(seg='D0',sys=r['system'],err=float(r['source_final_relative_error']),ierr=float(r['initial_relative_error']),it=int(r['iterations']),n=1144164,nnz=8032408))
for r in csv.DictReader(open(f'{L}/q1_residuals_D1.csv')):
    seg={'restart':'D1','later':'D1b'}[r['segment']]
    rows.append(dict(seg=seg,sys=r['system'].split('/')[1],err=float(r['final_relative_error']),ierr=float(r['initial_relative_error']),it=None,n=int(r['order']),nnz=int(r['csr_nnz'])))
for x in rows:
    m=meta[f"{x['seg']}/{x['sys']}"]
    if x['it'] is not None: assert x['it']==m['iterations'],x
    x['it']=m['iterations']; x['corr']=m['correction']; x['r0']=m['initial_residual']; x['rf']=m['final_residual']; x['t']=m['time']
assert len(rows)==60
lab={'D0':'D0（t0 段，t=0.0005–0.0025）','D1':'D1（restart 段，t≈44.0005–44.0025）','D1b':'D1b（later 段，t≈44.013–44.015）'}
lines=['| 段 | 系统数 | 时间范围 (s) | 阶数 n | CSR nnz | OpenFOAM 迭代 最小/中位/最大 | 初残差相对差 最大 | 终残差相对差 最小 / 中位 / 最大 | Q1 通过 |','|---|---:|---|---:|---:|---|---:|---|---:|']
for s in ['D0','D1','D1b']:
    g=[x for x in rows if x['seg']==s]; e=[x['err'] for x in g]; it=[x['it'] for x in g]; ts=sorted(float(x['t'].rstrip('s')) for x in g)
    ns={x['n'] for x in g}; zs={x['nnz'] for x in g}
    lines.append(f"| {s} | {len(g)} | {ts[0]:g}–{ts[-1]:g} | {'/'.join(map(str,ns))} | {'/'.join(map(str,zs))} | {min(it)} / {st.median(it):g} / {max(it)} | {max(x['ierr'] for x in g):.2e} | {min(e):.2e} / {st.median(e):.2e} / {max(e):.2e} | {sum(v<=0.01 for v in e)}/{len(g)} |")
# 按校正序号的迭代
lines+=['','| 段 | 校正 1 迭代中位 | 校正 2 | 校正 3 | 校正 4（pFinal） |','|---|---:|---:|---:|---:|']
for s in ['D0','D1','D1b']:
    lines.append(f"| {s} | "+' | '.join(f"{st.median([x['it'] for x in rows if x['seg']==s and x['corr']==c]):g}" for c in [1,2,3,4])+' |')
open(f'{OUT}/表1_分段统计.md','w').write('\n'.join(lines)+'\n')
with open(f'{OUT}/逐系统数据.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['segment','system','time','correction','iterations','openfoam_initial_residual','openfoam_final_residual','initial_relative_error','final_relative_error','order','csr_nnz'])
    for x in rows: w.writerow([x['seg'],x['sys'],x['t'],x['corr'],x['it'],x['r0'],x['rf'],x['ierr'],x['err'],x['n'],x['nnz']])
plt.rcParams['font.family']='DejaVu Sans'; plt.rcParams['axes.unicode_minus']=False; plt.rcParams['mathtext.fontset']='dejavusans'
C={'D0':'#1f77b4','D1':'#ff7f0e','D1b':'#2ca02c'}
fig,ax=plt.subplots(figsize=(8,4)); i=0
for s in ['D0','D1','D1b']:
    g=[x for x in rows if x['seg']==s]
    ax.scatter(range(i+1,i+1+len(g)),[x['err'] for x in g],c=C[s],s=18,label=s); i+=len(g)
ax.axhline(0.01,ls='--',c='k',lw=1); ax.text(1,0.013,'criterion 1%',fontsize=9)
ax.set_yscale('log'); ax.set_xlabel('system index (D0 1-20, D1 21-40, D1b 41-60)'); ax.set_ylabel('final-residual rel. diff |r_recomp - r_OF| / r_OF'); ax.legend(); ax.grid(alpha=.3,which='both')
fig.tight_layout(); fig.savefig(f'{OUT}/fig02.png',dpi=150); plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(10,4))
for s,off in zip(['D0','D1','D1b'],[-0.2,0,0.2]):
    g=[x for x in rows if x['seg']==s]
    axs[0].scatter([x['corr']+off for x in g],[x['it'] for x in g],c=C[s],s=18,label=s)
    axs[1].scatter([x['r0'] for x in g],[x['rf'] for x in g],c=C[s],s=18,label=s)
axs[0].set_xticks([1,2,3,4]); axs[0].set_xticklabels(['1','2','3','4 (pFinal)']); axs[0].set_xlabel('PIMPLE pressure correction index'); axs[0].set_ylabel('OpenFOAM GAMG iterations'); axs[0].legend(); axs[0].grid(alpha=.3)
axs[1].set_xscale('log'); axs[1].set_yscale('log'); axs[1].set_xlabel('OpenFOAM initial residual'); axs[1].set_ylabel('OpenFOAM final residual'); axs[1].grid(alpha=.3,which='both')
fig.tight_layout(); fig.savefig(f'{OUT}/fig03.png',dpi=150); plt.close(fig)
print('\n'.join(lines))
