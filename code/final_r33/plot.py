from report import *
import matplotlib as mpl
mpl.use('Agg');import matplotlib.pyplot as plt
font='./Windows/Fonts/Deng.ttf';mpl.font_manager.fontManager.addfont(font);plt.rcParams.update({'font.family':mpl.font_manager.FontProperties(fname=font).get_name(),'axes.unicode_minus':False,'font.size':12})
out=root/'final_r33';fig,(ax,ay)=plt.subplots(1,2,figsize=(13,5.4));fig.subplots_adjust(left=.075,right=.98,wspace=.26,bottom=.22,top=.76)
colors=['#26476b','#009583','#cb5925'];xx=np.arange(4)
for i,l in enumerate(['冻结 POD','单周期解调（非盲）','滑动 DMD（非盲）']):
 ax.bar(xx+(i-1)*.23,A[:,i],.21,color=colors[i],label=l)
 mask=(curves[3][:,0]>=14)&(curves[3][:,0]<=21);v=curves[3][:,i+1];ay.plot(curves[3][mask,0],100*(v[mask]/v[0]-1),color=colors[i],lw=2.3)
ax.scatter([1,3],[-18,16],color='black',marker='D',s=50,label='原文图 12 约值',zorder=5);ax.set(xticks=xx,xticklabels=['0°','90°','180°','270°'],ylabel='R (%)',xlabel='释放相位',title='四相位带符号最大偏离');ay.set(xlabel='释放后时间 τ',ylabel='相对 τ=5.1 的幅值变化 (%)',title='270°：冻结曲线既有抑制，也有增强');
for axx in [ax,ay]:axx.axhline(0,color='gray',lw=.8);axx.set_axisbelow(True);axx.grid(axis='y',alpha=.2);axx.spines[['top','right']].set_visible(False)
fig.legend(loc='upper center',ncol=4,frameon=False);fig.text(.07,.035,'数据：CRC 1976443–1976446，Re=100，P8；Nakamura 等 (2026)，PDF p.12。滑动 DMD 不是原文 tDMDpc。',fontsize=11)
with open(out/'R33.png','xb') as w:fig.savefig(w,format='png',dpi=150)
with open(out/'results.csv','x') as w:
 writer=csv.writer(w);writer.writerow('case,CRC_job,exit,bytes,items,core_h,steps,maxCo,R,dCl3,dCl21,R1973629,peak1973629,dR_pp,dpeak_pct,nonblind_demod_pct,nonblind_DMD_pct,f20,f_last,fit20,fit_last'.split(','));writer.writerows(rows)
from PIL import Image
print(Image.open(out/'R33.png').size);print(len(list(csv.DictReader(open(out/'results.csv')))));print([(str(f),f.stat().st_size) for f in out.glob('*.*')])