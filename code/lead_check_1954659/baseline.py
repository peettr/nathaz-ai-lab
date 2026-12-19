# Lead 独立复算：G0-b（CRC 1954659）受力时程 → St、Cl 幅值、平均 Cd；并出图
import numpy as np, sys
from pathlib import Path
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
H=Path(__file__).resolve().parent
O=Path(sys.argv[2]) if len(sys.argv)>2 else H
TITLE=sys.argv[3] if len(sys.argv)>3 else '对照组 G0-b：起振后进入稳定周期涡脱'
SRC=sys.argv[4] if len(sys.argv)>4 else '数据：CRC 1954659 受力时程；二维圆柱 Re=100，60D，240×590，首层 0.005D（对照配置，不作 G0 判定）'
NAME=sys.argv[5] if len(sys.argv)>5 else 'G0b_受力时程.png'
f=Path(sys.argv[1]) if len(sys.argv)>1 else H.parent/'pair_1214c/audit_1954659/main_report/forces/0/forces.dat'
rows=np.array([[float(y) for y in l.replace('(',' ').replace(')',' ').split()] for l in open(f) if l.strip() and not l.startswith('#')])
t=rows[:,0]; q=0.5*1*1**2*1*0.1   # 0.5ρU²·D·展向厚度
Cd=(rows[:,1]+rows[:,4])/q; Cl=(rows[:,2]+rows[:,5])/q
up=np.where((Cl[:-1]<0)&(Cl[1:]>=0))[0]
z=t[up]-Cl[up]*(t[up+1]-t[up])/(Cl[up+1]-Cl[up])   # 线性插值上穿零点
z=z[-7:]; P=np.diff(z); amp=[];cd=[]
for a,b in zip(z[:-1],z[1:]):
    m=(t>=a)&(t<=b); amp.append((Cl[m].max()-Cl[m].min())/2)
    tt=np.r_[a,t[m],b]; cc=np.interp(tt,t,Cd); cd.append(np.trapz(cc,tt)/(b-a))
St=1/P.mean(); A=np.mean(amp); C=np.trapz(np.interp(np.r_[z[0],t[(t>z[0])&(t<z[-1])],z[-1]],t,Cd),np.r_[z[0],t[(t>z[0])&(t<z[-1])],z[-1]])/(z[-1]-z[0])
out=f"区间 {z[0]:.5f}–{z[-1]:.5f}\nSt {St:.6f}（目标 0.164，差 {St/0.164-1:+.3%}）\nCl 幅值 {A:.6f}（目标 0.32，差 {A/0.32-1:+.3%}）\n平均 Cd {C:.6f}（目标 1.32，差 {C/1.32-1:+.3%}）\n逐周期 St {np.round(1/P,5)}\n逐周期 Cl 幅值 {np.round(amp,5)}\n逐周期 Cd {np.round(cd,5)}\n"
print(out); (O/'baseline.txt').write_text(out,encoding='utf-8')
fm.fontManager.addfont('./Windows/Fonts/msyh.ttc'); plt.rcParams['font.family']='Microsoft YaHei'
fig,ax=plt.subplots(2,1,figsize=(8,5),dpi=160,sharex=True)
for a,y,lab,ref in ((ax[0],Cl,'升力系数 Cl',None),(ax[1],Cd,'阻力系数 Cd',1.32)):
    a.plot(t,y,color='#257de0',lw=1); a.set_ylabel(lab); a.grid(axis='y',color='#e6e6e6',lw=.7)
    for s in ('top','right'): a.spines[s].set_visible(False)
    a.axvspan(z[0],z[-1],color='#f2a600',alpha=.15,lw=0)
ax[1].set_ylim(1.2,1.6); ax[1].axhline(1.32,color='#666666',lw=.8,ls='--'); ax[1].text(2,1.33,'文献平均 Cd 1.32',fontsize=8,color='#333333')
ax[0].text(z[0],2.6,'阴影为统计用的末 6 个周期',fontsize=8,color='#333333')
ax[1].set_xlabel('时间 t（D/U∞）'); ax[0].set_title(TITLE,loc='left',fontsize=12)
fig.text(.01,.005,SRC,fontsize=7.5,color='#666666')
fig.tight_layout(rect=(0,.03,1,1)); fig.savefig(O/NAME)
