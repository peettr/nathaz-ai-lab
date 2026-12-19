import csv,matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
R=[r for r in csv.DictReader(open('recheck_b1.csv')) if r['tier']=='64']
C={'AI':'#2a78d6','GFS':'#eb6834'};M={'AI':'o','GFS':'s'};ink='#333333'
plt.rcParams.update({'font.size':10,'font.family':'DejaVu Sans','text.color':ink,'axes.labelcolor':ink,'xtick.color':ink,'ytick.color':ink})
f,ax=plt.subplots(1,2,figsize=(10.5,5.4),sharey=True)
y={};p=0
for r in R:
    if r['lead']=='24h' and p: p+=.6
    y[r['event'],r['lead']]=p;p+=1
for r in R:
    Y=y[r['event'],r['lead']]
    for k,a in (('pos_km',ax[0]),('dt_min',ax[1])):
        v={m:(abs(float(r[f'{m}_{k}'])) if r[f'{m}_{k}'] else None) for m in C}
        edge=270  # N3 48 h GFS: window end 22:50 minus observed onset 18:20 = 270 min lower bound
        xs=[x if x is not None else edge for x in v.values()]
        a.plot(xs,[Y,Y],color='#c9c9c9',lw=2,zorder=1)
        for m in C:
            cens=k=='dt_min' and r[m+'_cens']
            x=v[m] if v[m] is not None else edge
            a.plot(x,Y,M[m],ms=15 if cens=='R' else 9,mfc=('none' if cens=='R' else 'white') if cens else C[m],mec=C[m] if cens else 'white',mew=2 if cens else 1.5,zorder=3)
            if cens: a.annotate('',(x+45,Y),xytext=(x+9,Y),arrowprops=dict(arrowstyle='->',color=C[m],lw=2))
            if cens: a.annotate('GFS: none in window' if cens=='R' else 'already present at window start',(x,Y),xytext=(0,-17),textcoords='offset points',ha='center' if cens=='R' else 'right',fontsize=8)
ax[0].set_yticks(list(y.values()),[f'{e}  {l[:-1]} h' for e,l in y]);ax[0].invert_yaxis()
for r in R:
    ok=r['frozen']=='不差于'
    ax[1].text(1.02,y[r['event'],r['lead']],'not worse' if ok else 'fails',transform=ax[1].get_yaxis_transform(),va='center',fontweight='normal' if ok else 'bold')
ax[1].text(1.02,-.75,'AI vs GFS',transform=ax[1].get_yaxis_transform(),fontsize=9)
ax[0].set_xlabel('Storm position error (km)\nmodel centroid to observed centroid, at anchor time');ax[1].set_xlabel('Storm onset error, absolute (min)\nopen marker = censored, arrow = error is at least this')
ax[0].set_xlim(0,230);ax[1].set_xlim(-10,390)
for a in ax:
    a.grid(axis='x',color='#e6e6e6',lw=.8);a.set_axisbelow(True);a.tick_params(length=0)
    for s in('top','right','left'):a.spines[s].set_visible(False)
h=[plt.Line2D([],[],marker=M[m],color='none',mfc=C[m],mec='white',ms=9,label=l) for m,l in(('AI','GraphCast-driven WRF'),('GFS','GFS-driven WRF'))]
f.legend(handles=h,loc='upper left',bbox_to_anchor=(.07,.93),ncol=2,frameon=False)
f.text(.075,.955,'GC37x batch 1 (interim, not a conclusion): the AI-driven run fails only at 72 h',fontsize=12,weight='bold')
f.text(.075,.012,'Objects ≥40 dBZ and ≥64 km². Pass: AI position error ≤ GFS + 50 km, AI onset error ≤ GFS + 60 min, and existence. 3 events, 4 km WRF 4.0.3.',fontsize=8)
f.subplots_adjust(left=.085,right=.9,top=.85,bottom=.18,wspace=.08);f.savefig('GC37x_b1_errors_v2.png',dpi=170)
