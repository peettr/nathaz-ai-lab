import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
fontManager.addfont('./Windows/Fonts/msyh.ttc'); plt.rcParams['font.family']='Microsoft YaHei'; plt.rcParams['axes.unicode_minus']=False
d={}
for f in ('force_0p05.csv','force_A1A2_0p05.csv'):
  for l in open(f):
    if l[0]=='#' or l.startswith('Loading'): continue
    k,*v=l.split(','); d.setdefault(k,[]).append([float(x) for x in v])
d={k:np.array(v) for k,v in d.items()}
G=[('粗网格 W2c\n(20 层，横截面粗)','C1','C2'),('20 层 W2-20','A1','A2'),('10 层 W2-10','A3','A4')]
DM,DR='#257de0','#f47230'; INK,SEC,GR='#191919','#666666','#e7e7e7'
f,ax=plt.subplots(1,2,figsize=(13,5.2),gridspec_kw=dict(wspace=.22))
for j,(col,nm,fn,ref) in enumerate(((1,'平均阻力 C_D',np.mean,[(2.1,'实验估计 2.1 (Lyn 1995)'),(2.18,'DNS 2.18 (Trias 2015)')]),(2,'升力脉动 C_L,rms',np.std,[(1.32,'实验 1.32 (Vickery 1966)'),(1.71,'DNS 1.71 (Trias 2015)')]))):
    p=ax[j]
    for i,(lab,m,r) in enumerate(G):
        for off,arm,c in ((-.12,m,DM),(.12,r,DR)):
            v=[fn(d[f'{arm}_r{q}'][:,col]) for q in (1,2)]
            p.plot([i+off]*2,v,color=c,lw=2,zorder=2)
            p.scatter([i+off]*2,v,s=70,color=c,edgecolor='white',linewidth=2,zorder=3)
    for y,t in ref:
        p.axhline(y,color=SEC,lw=1,ls=(0,(4,3)),zorder=1); p.text(2.45,y,t,va='bottom',ha='right',fontsize=9.5,color=SEC)
    p.set_xticks(range(3)); p.set_xticklabels([g[0] for g in G],fontsize=10.5,color=INK)
    p.set_title(nm,loc='left',fontsize=13,color=INK,weight='bold',pad=8)
    p.grid(axis='y',color=GR,lw=.8); p.set_axisbelow(True); p.set_xlim(-.5,2.5)
    for s in ('top','right'): p.spines[s].set_visible(False)
    for s in ('left','bottom'): p.spines[s].set_color('#c2c2c2')
    p.tick_params(colors=SEC,labelsize=10)
ax[0].scatter([],[],color=DM,s=60,label='Δmax'); ax[0].scatter([],[],color=DR,s=60,label='Δ_R')
ax[0].legend(frameon=False,loc='upper right',fontsize=11)
f.suptitle('每个点是一个副本（各 30 个涡脱周期），竖线连同一方法的两个副本',x=.125,y=1.0,ha='left',fontsize=12,color=SEC)
f.savefig('summary_CD_CLrms.png',dpi=130,bbox_inches='tight',facecolor='white')
