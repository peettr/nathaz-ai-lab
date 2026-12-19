import csv,collections,sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
src='../readback_1987625/'
grids=[('W2c','C1','C2','粗网格 W2c'),('W2-20','A1','A2','20 层'),('W2-10','A3','A4','10 层')]
def face(s):
    return 'front' if (s<0.5 or s>3.5) else 'side' if (s<1.5 or s>2.5) else 'rear'
out=open('cp_face_table.csv','w'); out.write('grid,arm,replica,face,Cp_mean,Cp_rms\n')
plt.rcParams['font.family']=['Microsoft YaHei','SimHei','DejaVu Sans']
fig,ax=plt.subplots(2,3,figsize=(15,7.5),sharex=True)
for j,(g,a,b,t) in enumerate(grids):
    rows=list(csv.DictReader(open(src+g+'_wall.csv')))
    acc=collections.defaultdict(list)
    for r in rows:
        acc[(r['arm'],r['replica'],face(float(r['s_D'])))].append((float(r['Cp_mean']),float(r['Cp_rms'])))
    for k,v in sorted(acc.items()):
        out.write(f"{g},{k[0]},{k[1]},{k[2]},{sum(x for x,_ in v)/len(v):.4f},{sum(y for _,y in v)/len(v):.4f}\n")
    for arm,col,lab in [(a,'#257de0','Δmax'),(b,'#f47230','Δ_R')]:
        for rep,ls in [('1','-'),('2','--')]:
            rr=sorted([r for r in rows if r['arm']==arm and r['replica']==rep],key=lambda r:float(r['s_D']))
            s=[float(r['s_D']) for r in rr]
            ax[0,j].plot(s,[float(r['Cp_mean']) for r in rr],ls,color=col,lw=1.4,label=f'{lab} 副本{rep}')
            ax[1,j].plot(s,[float(r['Cp_rms']) for r in rr],ls,color=col,lw=1.4)
    ax[0,j].set_title(t,pad=16)
    for i in range(2):
        for c in (0.5,1.5,2.5,3.5): ax[i,j].axvline(c,color='#999',lw=0.6)
        ax[i,j].grid(alpha=0.3)
    ax[1,j].set_xlabel('沿周长 s/D（0=迎风面中心，顺时针；竖线为角点）')
ax[0,0].set_ylabel('平均风压系数 Cp'); ax[1,0].set_ylabel('脉动风压系数 Cp,rms')
ax[0,0].legend(fontsize=9)
for j in range(3):
    for x,l in [(0.25,'迎风'),(1,'上侧'),(2,'背风'),(3,'下侧')]:
        ax[0,j].text(x,1.02,l,transform=ax[0,j].get_xaxis_transform(),ha='center',fontsize=8,color='#555')
fig.suptitle('方柱中截面 z/D=2 风压分布：Δmax（蓝）与 Δ_R（橙），实线副本1、虚线副本2，首读窗口时间平均',y=0.995)
fig.tight_layout(); fig.savefig('Cp_three_grids.png',dpi=130)
