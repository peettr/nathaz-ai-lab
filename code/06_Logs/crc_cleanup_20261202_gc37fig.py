import json,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
j=json.load(open('06_Logs/k_gc37_judge/verdict_gc37_final_20261121.json'))['cells']
keys=[k for k in ('E1_24h','E1_48h','E1_72h','R1_24h','R1_48h','R1_72h','R2_24h','R2_48h','R2_72h') if k in j]
ai=[j[k]['formal']['64']['position_distance_km']['AI'] for k in keys]; gf=[j[k]['formal']['64']['position_distance_km']['GFS'] for k in keys]
v=[j[k]['cell'] for k in keys]
fig,ax=plt.subplots(figsize=(9,3.8)); x=range(len(keys))
ax.bar([i-0.2 for i in x],ai,0.4,label='GraphCast-driven WRF',color='#1f77b4'); ax.bar([i+0.2 for i in x],gf,0.4,label='GFS-driven WRF',color='#ff7f0e')
ax.set_xticks(list(x)); ax.set_xticklabels([k.replace('_',' ') for k in keys]); ax.set_ylabel('64 km$^2$ storm-object position error (km)')
for i,t in enumerate(v): ax.text(i,max(ai[i],gf[i])+8,{'不差于':'not worse','非不差于':'worse'}.get(t,'no verdict'),ha='center',fontsize=7)
ax.legend(fontsize=8); ax.set_title('GC37 round 1: per-cell verdict (main reading, nearest grid point)',fontsize=9); fig.tight_layout()
fig.savefig('04_Decisions/figs_CRC结果图文报告_20261202/gc37_position_by_cell.png',dpi=130)
print(list(zip(keys,[round(a) for a in ai],[round(g) for g in gf],v)))
