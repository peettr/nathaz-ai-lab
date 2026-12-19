from pathlib import Path as P
import sys,hashlib,csv,json,ast,datetime as dt
D=P(__file__).resolve().parent; R=D.parents[1]/'k_gc37x_prereg'; O=P('./16_PETW/02_Subprojects/WRF_Modeling/07_Validation/lab_K_gc37x/readout_obs_v1')
def save(fn,x):
 with (D/fn).open('x') as f:f.write(x if isinstance(x,str) else json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
audit={}
def verify(f,h=None):
 a=sha(f);assert not h or a==h,f
 audit[str(f)]=dict(sha256=a,expected=h,bytes=f.stat().st_size)
verify(R/'FROZEN_SHA256.txt')
for l in (R/'FROZEN_SHA256.txt').read_text().splitlines():
 h,n=l.split(None,1)
 if n in ['events_gc37x.json','event_times_bbox_gc37x.json','judge_gc37_v4.py','run_judge_gc37_v4.py'] or '定稿_20261123' in n:verify((R/n).resolve(),h)
assert len(audit)==6
sys.path.insert(0,str(R));import judge_gc37_v4 as j
F=next(ast.literal_eval(x.value) for x in ast.parse((R/'run_judge_gc37_v4.py').read_text()).body if isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')=='F')
c=json.loads((R/'events_gc37x.json').read_text()); events=json.loads((R/'event_times_bbox_gc37x.json').read_text())['events'];passes=[];out=[]
for x in c['main'][10:]+c['secondary']:
 k=x['order']; e=events[k];assert e['id']==x['id'] and e['station']==x['station']
 b=O/('delivery_batch1_N1-N13' if k.startswith('N') else 'delivery_batch2_S1-S8');mf=b/'MANIFEST.json';verify(mf);m=json.loads(mf.read_text());src=m['events'][k]
 for f in ['inventory/sites.json',k+'_OBS_objects.csv',k+'_onset.csv',k+'_coverage.csv']:verify(b/f,m['files'][f]['sha256'])
 def rows(t):
  with open(b/(k+'_'+t+'.csv')) as f:return list(csv.DictReader(f))
 obj=rows('OBS_objects');cov=rows('coverage');on,=[r for r in rows('onset') if int(r['tier'])==64];sites=[s['site'] for s in json.loads((b/'inventory/sites.json').read_text())[k]]
 assert all(r['event']==k for r in obj+cov+[on]) and all(r['member']=='OBS' and float(r['station_lat'])==e['lat'] and float(r['station_lon'])==e['lon'] for r in obj)
 assert e['onset_win']==[on['window_start'],on['window_end']]
 g=j.gate_event(e,obj,on,cov,sites,F,None);a=g['radar_detail'];assert a['n_frames']==37
 sub=[r for r in cov if e['exist_win'][0]<=r['time_utc']<=e['exist_win'][1]]; old=sum(float(r['coverage150_valid_reflectivity'])<.8 for r in sub)+a['n_rows_absent'];matches=[r for r in obj if j.exists_in_window([r],'OBS',64,e['exist_win'],F)]
 if g['reason'] is None:passes.append(k)
 record=dict(event=e,source=src,delivery=str(b),gate=g,onset64=on,matched_rows=len(matches),exist_frames=len(set(r['time_utc'] for r in matches)),old_valid_below=old,old_gate_reason=j.event_gate(on,g['obs_exist150_64'],old>18,None),geom_min=min([float(r['coverage150_geometric']) for r in sub]+([0] if len(sub)<37 else [])),missing_counts={s:round(v*37) for s,v in a['missing_scan_frac'].items()})
 save('GATE_'+k+'.json',record);out.append(record);print(k,g['reason'],record['missing_counts'],record['geom_min'],a['geometric_lt_frac'],on['first_utc'],g['obs_left_censored'],len(matches),old)
 if len(passes)==3:break
assert len(passes)==3 and all(sha(P(f))==v['sha256'] for f,v in audit.items());save('INPUT_SHA256_AUDIT.json',audit);print(passes,len(audit))
