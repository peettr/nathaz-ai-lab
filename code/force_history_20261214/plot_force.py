import numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager
fontManager.addfont('./Windows/Fonts/msyh.ttc'); plt.rcParams['font.family']='Microsoft YaHei'; plt.rcParams['axes.unicode_minus']=False
d={}
for l in open('force_0p05.csv'):
    if l[0]=='#' or l.startswith('Loading'): continue
    k,*v=l.split(','); d.setdefault(k,[]).append([float(x) for x in v])
d={k:np.array(v) for k,v in d.items()}
DM,DR='#257de0','#f47230'; INK,SEC,GR='#191919','#666666','#e7e7e7'
def fig(name,title,rows,st):
    f,ax=plt.subplots(4,2,figsize=(15,9),sharex=True,sharey='col',gridspec_kw=dict(width_ratios=[1,1],hspace=.28,wspace=.12))
    for i,(k,lab,c) in enumerate(rows):
        a=d[k]; x=(a[:,0]-a[0,0])*st
        for j,(col,nm) in enumerate(((2,'C_L'),(1,'C_D'))):
            p=ax[i,j]; y=a[:,col]; p.plot(x,y,color=c,lw=1.1)
            p.grid(axis='y',color=GR,lw=.8); p.set_axisbelow(True)
            for s in ('top','right'): p.spines[s].set_visible(False)
            for s in ('left','bottom'): p.spines[s].set_color('#c2c2c2')
            p.tick_params(colors=SEC,labelsize=10); p.set_xlim(0,30)
            t=f'{lab}    标准差 {y.std():.3f}' if j==0 else f'{lab}    平均 {y.mean():.3f}'
            p.set_title(t,loc='left',fontsize=11.5,color=INK,pad=5)
            if j==1: p.axhline(y.mean(),color=INK,lw=1,ls=(0,(5,3)))
    ax[0,0].annotate('升力系数 C_L',(0,1.28),xycoords='axes fraction',fontsize=13,color=INK,weight='bold')
    ax[0,1].annotate('阻力系数 C_D（虚线为平均）',(0,1.28),xycoords='axes fraction',fontsize=13,color=INK,weight='bold')
    for j in (0,1): ax[3,j].set_xlabel('统计段内的涡脱周期数（按参考频率换算）',color=SEC,fontsize=11)
    f.suptitle(title,x=.125,y=.985,ha='left',fontsize=15,color=INK,weight='bold')
    f.savefig(name,dpi=130,bbox_inches='tight',facecolor='white'); plt.close(f)
fig('force_W2-10.png','10 层网格：阻力、升力时程',[('A3_r1','Δmax 副本1（读数用）',DM),('A3_r2','Δmax 副本2（读数未用）',DM),('A4_r1','Δ_R 副本1（读数用）',DR),('A4_r2','Δ_R 副本2（读数未用）',DR)],.1231)
fig('force_W2c.png','粗网格 W2c：阻力、升力时程',[('C1_r1','Δmax 副本1（读数用）',DM),('C1_r2','Δmax 副本2（读数未用）',DM),('C2_r1','Δ_R 副本1（读数用）',DR),('C2_r2','Δ_R 副本2（读数用）',DR)],.1219)
