# Public report figures for L26.31 D8 (read-only from judge output). Run from the line root.
import json,statistics as st,sys
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt;import matplotlib.font_manager as fm;fm.fontManager.addfont('./Windows/Fonts/msyh.ttc')
plt.rcParams.update({'font.family':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#666666','axes.labelcolor':'#191919','xtick.color':'#666666','ytick.color':'#666666'})
D=json.load(open('06_Logs/L26.31/d8/judge_d8/D8_复算.json'))['horizons'];O=sys.argv[1]
ARM=['a0','a1','a2','a3','a4'];NAME={'a0':'A0 无文字','a1':'A1 LLM 文字','a2':'A2 错配文字','a3':'A3 模板文字','a4':'A4 常向量'}
COL={'a0':'#257de0','a1':'#f47230','a2':'#00b894','a3':'#f2a600','a4':'#ee7fac'};T=2.7764451052
SEEDS=[11,23,37,53,71];LEADS=['6h','24h','48h','72h']
def ci(x):m=st.mean(x);h=T*st.stdev(x)/5**.5;return m,m-h,m+h
# fig1 skill vs baselines, z500
f,ax=plt.subplots(figsize=(6.4,3.6));hrs=[6,24,48,72]
for k,lab,c,ls in[('persistence','持续性预报','#666666','--'),('climatology','气候平均','#999999',':')]:
  ax.plot(hrs,[D[h][k]['z'] for h in LEADS],ls,color=c,lw=2,label=lab)
ax.plot(hrs,[D[h]['rmse_means']['a0']['z'] for h in LEADS],'-o',color=COL['a0'],lw=2,ms=8,label='A0 小 ViT（五种子均值）')
ax.set_xlabel('预报时效 (h)');ax.set_ylabel('z500 RMSE (m²/s²)');ax.set_xticks(hrs);ax.legend(frameon=False);ax.grid(axis='y',color='#e6e6e6')
ax.set_title('图 1  基础模型相对两种朴素预报的误差',loc='left',fontsize=10);f.tight_layout();f.savefig(O+'/fig1_skill.png',dpi=150);plt.close()
# fig2 per-seed I by arm at 48h
f,ax=plt.subplots(figsize=(6.4,3.8))
for i,a in enumerate(ARM):
  v=[100*x for x in D['48h']['I_seed'][a]];ax.scatter(v,[i]*5,s=60,color=COL[a],edgecolor='white',linewidth=2,zorder=3)
  ax.plot([st.mean(v)]*2,[i-.3,i+.3],color='#191919',lw=2)
  for s,x in zip(SEEDS,v):
    if s==23 and a=='a0':ax.annotate('种子 23',(x,i),xytext=(0,9),textcoords='offset points',ha='center',fontsize=8,color='#666666')
ax.set_yticks(range(5));ax.set_yticklabels([NAME[a] for a in ARM]);ax.invert_yaxis();ax.axvline(0,color='#bbbbbb',lw=1)
ax.set_xlabel('48 h 主指标 I（%，相对 A0 五种子均值的改善；竖线为均值）');ax.grid(axis='x',color='#eeeeee')
ax.set_title('图 2  五个方案、五个种子的 48 h 主指标',loc='left',fontsize=10);f.tight_layout();f.savefig(O+'/fig2_seeds.png',dpi=150);plt.close()
# fig3 paired differences with CI at 48h
f,ax=plt.subplots(figsize=(6.4,3.4));rows=[('a4','A1 − A4（常向量）'),('a2','A1 − A2（错配文字）'),('a3','A1 − A3（模板文字）'),('a0','A1 − A0（无文字）')]
for i,(a,lab) in enumerate(rows):
  m,l,u=ci([100*x for x in D['48h']['A1_diffs'][a]]);ax.plot([l,u],[i,i],color=COL[a],lw=2);ax.scatter([m],[i],s=64,color=COL[a],edgecolor='white',linewidth=2,zorder=3)
  ax.annotate(f'{m:+.2f} [{l:+.2f}, {u:+.2f}]',(u,i),xytext=(6,0),textcoords='offset points',va='center',fontsize=8,color='#191919')
ax.axvspan(-1,1,color='#f2f2f2',zorder=0);ax.axvline(2,color='#666666',ls='--',lw=1);ax.text(2,-.6,'目标效应 +2%',fontsize=8,color='#666666',ha='center')
ax.axvline(0,color='#bbbbbb',lw=1);ax.set_yticks(range(4));ax.set_yticklabels([r[1] for r in rows]);ax.invert_yaxis();ax.set_xlim(-1.5,3.2);ax.set_ylim(3.6,-1)
ax.set_xlabel('48 h 主指标配对差（百分点；点为均值，线为 95% t 区间，n=5；灰带为 ±1）')
ax.set_title('图 3  LLM 文字相对各对照的配对差',loc='left',fontsize=10);f.tight_layout();f.savefig(O+'/fig3_paired.png',dpi=150);plt.close()
# fig4 across leads
f,ax=plt.subplots(figsize=(6.4,3.4));hrs=[6,24,48,72]
for a,lab,dx in[('a2','A1 − A2（错配文字）',-1.2),('a4','A1 − A4（常向量）',1.2)]:
  r=[ci([100*x for x in D[h]['A1_diffs'][a]]) for h in LEADS]
  ax.errorbar([h+dx for h in hrs],[x[0] for x in r],yerr=[[x[0]-x[1] for x in r],[x[2]-x[0] for x in r]],fmt='o',ms=8,color=COL[a],mec='white',mew=2,lw=2,capsize=0,label=lab)
ax.axhspan(-1,1,color='#f2f2f2',zorder=0);ax.axhline(0,color='#bbbbbb',lw=1);ax.set_xticks(hrs);ax.set_xlabel('预报时效 (h)');ax.set_ylabel('主指标配对差（百分点）');ax.set_ylim(-1.2,1.2);ax.legend(frameon=False,loc='upper left')
ax.set_title('图 4  各预报时效的内容对照（95% t 区间）',loc='left',fontsize=10);f.tight_layout();f.savefig(O+'/fig4_leads.png',dpi=150);plt.close()
