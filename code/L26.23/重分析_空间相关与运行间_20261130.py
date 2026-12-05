import csv,json,sys,numpy as np
S2,R1,Z,OUT=sys.argv[1:5]
rd=lambda p:{int(r['tap_id']):r for r in csv.DictReader(open(p))}
a,b=rd(S2),rd(R1); z={int(r['tap_id']):r for r in csv.DictReader(open(Z))}
ids=sorted(i for i in a if a[i]['zone']=='side_separated'); assert len(ids)==216
res={}
for P in ['50','90']:
  g=lambda r,k:float(r[f'neg_{P}_{k}'])
  D=np.array([g(b[i],'LES')-g(a[i],'LES') for i in ids]); med=float(np.median(D))
  rng=np.random.default_rng(4101009); tb=np.array([np.median(rng.choice(D,216)) for _ in range(2000)])
  out={'medD':med,'tap_CI90':np.quantile(tb,[.05,.95]).tolist(),'tap_SE':float(tb.std(ddof=1))}
  for name,key in [('row',lambda i:(z[i]['face'],round(float(z[i]['z_m']),4))),('col',lambda i:(z[i]['face'],round(float(z[i]['x_m']),4),round(float(z[i]['y_m']),4)))]:
    blocks={}
    for k,i in enumerate(ids): blocks.setdefault(key(i),[]).append(k)
    bl=list(blocks.values()); rng=np.random.default_rng(4101009); bb=[]
    for _ in range(2000):
      pick=rng.integers(0,len(bl),len(bl)); bb.append(np.median(np.concatenate([D[bl[j]] for j in pick])))
    bb=np.array(bb); se=float(bb.std(ddof=1))
    out[name]={'n_blocks':len(bl),'CI90':np.quantile(bb,[.05,.95]).tolist(),'SE':se,'N_eff':216*out['tap_SE']**2/se**2}
  h=[np.median([g(b[i],x)-g(a[i],y) for i in ids]) for x,y in [('halfA_LES','halfA_LES'),('halfB_LES','halfB_LES'),('halfA_LES','halfB_LES'),('halfB_LES','halfA_LES')]]
  s_half=float(np.std(h,ddof=1)); s_run=s_half/np.sqrt(2)
  se_blk=max(out['row']['SE'],out['col']['SE']); se_tot=float(np.sqrt(se_blk**2+s_run**2))
  out.update(half_medians=[float(x) for x in h],s_half=s_half,s_run=float(s_run),SE_tot=se_tot,CI90_combined=[med-1.645*se_tot,med+1.645*se_tot])
  lo,hi=out['CI90_combined']; out['verdict']='可分辨·无影响成立' if (lo>=-.10 and hi<=.10) else '本规模分不出'
  res['P'+P]=out
json.dump(res,open(OUT,'w'),ensure_ascii=False,indent=1)
for P,o in res.items(): print(P,'med %.4f tapCI [%.4f,%.4f] row %d blk CI [%.4f,%.4f] Neff %.0f | col %d blk CI [%.4f,%.4f] Neff %.0f | halves %s s_run %.4f | comb [%.4f,%.4f] %s'%(o['medD'],*o['tap_CI90'],o['row']['n_blocks'],*o['row']['CI90'],o['row']['N_eff'],o['col']['n_blocks'],*o['col']['CI90'],o['col']['N_eff'],[round(x,3) for x in o['half_medians']],o['s_run'],*o['CI90_combined'],o['verdict']))
