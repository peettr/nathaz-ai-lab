# 从 CRC 1953909 原始日志复算：逐步 Δt、压力首次修正初始残差 p1、近壁扩散数 D=ν·Δt/Δr²（ν=0.01，首层 0.001D）
import gzip,re,csv,math,sys
from pathlib import Path
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
H=Path(__file__).resolve().parent; RAW=H.parent/'audit_1953909/raw'
fm.fontManager.addfont('./Windows/Fonts/msyh.ttc'); plt.rcParams['font.family']='Microsoft YaHei'; plt.rcParams['axes.unicode_minus']=False
def load(k):
    rows=[];dt=2e-4;pend=None
    for l in gzip.open(RAW/k/'pimpleFoam.log.gz','rt'):
        if l.startswith('Courant Number '): co=float(l.split('max:')[1])
        elif l.startswith('deltaT ='): dt=float(l.split('=')[1])
        elif l.startswith('Time ='): pend=[float(l.split('=')[1].strip().rstrip('s')),dt,co]; p=None
        elif 'Solving for p,' in l and pend and p is None: p=float(re.search(r'Initial residual = ([^,]+)',l)[1])
        elif l.startswith('ExecutionTime') and pend: rows.append(pend+[p]); pend=None
    return rows
names={'bench4':'F 固定步长 0.0002','screenD1':'D1 步长上限 0.001','screenD2':'D2 步长上限 0.002','screenP':'P 压力修正 4 次','screenB':'B 原设置','screenO':'O 外迭代 2 次','screenE':'E 一阶 Euler'}
data={k:load(k) for k in names}
with open(H/'growth.csv','w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f); w.writerow(['算例','p1 首次>0.5 的步','该步 Δt','该步 D','每步放大倍数(p1 在 0.04–0.5 的增长段)','增长段步数','增长段 Δt 是否固定'])
    for k,r in data.items():
        hit=next((i for i in range(10,len(r)) if r[i][3]>.5),None)
        if hit is None: w.writerow([names[k],'未出现','%.2e'%r[-1][1],'%.1f'%(r[-1][1]*1e4),'无增长','','是']); continue
        i=hit
        while i>0 and r[i-1][3]<r[i][3] and r[i-1][3]>.04: i-=1
        j=hit-1; n=j-i
        g=(r[j][3]/r[i][3])**(1/n) if n>0 else float('nan')
        w.writerow([names[k],hit+1,'%.2e'%r[hit][1],'%.1f'%(r[hit][1]*1e4),'%.2f'%g,n+1,'是' if abs(r[i][1]/r[j][1]-1)<.01 else '否'])
print((H/'growth.csv').read_text(encoding='utf-8-sig'))
fig,ax=plt.subplots(figsize=(8,4.6),dpi=160)
S=[('screenD2','#257de0',(19,1.25),'步长上限 0.002'),('screenD1','#f47230',(21.5,0.33),'步长上限 0.001'),('screenP','#00b894',(47,0.33),'压力修正 4 次'),('bench4','#f2a600',(62,0.0026),'固定步长 0.0002（100 步内未见放大）')]
for k,c,xy,t in S:
    r=data[k][:100]; ax.plot(range(1,len(r)+1),[x[3] for x in r],color=c,lw=2,label=t)
    ax.text(*xy,t,color='#333333',fontsize=9)
ax.set_yscale('log'); ax.set_xlim(0,100); ax.set_ylim(8e-4,2)
ax.set_xlabel('计算步数'); ax.set_ylabel('压力首次修正的初始残差')
ax.set_title('步长固定后误差仍逐步放大，步长越小放大越慢',loc='left',fontsize=12)
ax.grid(axis='y',color='#e6e6e6',lw=.7); ax.set_axisbelow(True)
for s in ('top','right'): ax.spines[s].set_visible(False)
ax.legend(loc='lower left',bbox_to_anchor=(0.0,0.0),fontsize=8,frameon=False,ncol=1)
fig.text(.01,.005,'数据：CRC 1953909 求解日志，二维圆柱 Re=100，60D 外径，240×590 网格，首层 0.001D',fontsize=7.5,color='#666666')
fig.tight_layout(rect=(0,.03,1,1)); fig.savefig(H/'失稳增长.png')
