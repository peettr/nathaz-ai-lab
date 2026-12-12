"""L26.12 P1 候选 1 只数场次（Lead 12-01；不跑模型）。
冻结规则：对 cohort_2021.json 中 2021 年全部 46 场，每场取「最早一个 6 小时整点（00/06/12/18 UTC）、USA_WIND（缺则 WMO_WIND）≥34 kt、且 t+24/48/72 的 IBTrACS 位置都存在」的时次作起报时次；起报时次须 ≤2021-12-31 18:00（ERA5 副本末时次）。
位置存在的判定与 intervene_P1.py 相同：IBTrACS 中 (SID, ISO_TIME) 行存在且 LAT/LON 可解析。"""
import csv,json,sys
from datetime import datetime,timedelta
IB=sys.argv[1]
c=json.load(open('../step2/cohort_2021.json'));tests=[r for r in c if r['year']>=2021];sids={r['sid'] for r in tests}
pos={};ts=[]
for b in ('NA','WP'):
 with open(f'{IB}/ibtracs.{b}.list.v04r01.csv',newline='') as f:
  for row in csv.DictReader(f):
   sid=row['SID'].strip()
   if sid not in sids:continue
   t=row['ISO_TIME'].strip()
   try:pos[(sid,t)]=(float(row['LAT']),float(row['LON']))
   except ValueError:continue
   w=None
   for k in ('USA_WIND','WMO_WIND'):
    try:w=float(row[k]);break
    except (ValueError,KeyError):pass
   if w is not None and w>=34 and t[-8:] in ('00:00:00','06:00:00','12:00:00','18:00:00'):ts.append((sid,t,w,pos[(sid,t)]))
fmt='%Y-%m-%d %H:%M:%S';last=datetime(2021,12,31,18)
choice={};old={r['sid']:r['time'] for r in tests}
for sid,t,w,p in sorted(ts,key=lambda x:(x[0],x[1])):
 if sid in choice:continue
 t0=datetime.strptime(t,fmt)
 if t0>last:continue
 if all((sid,(t0+timedelta(hours=h)).strftime(fmt)) in pos for h in (24,48,72)):
  choice[sid]={'sid':sid,'time':t,'lat':p[0],'lon':p[1],'wind_kt':w,'same_as_P1_run1':t==old[sid]}
run1=json.load(open('../stepP1/run1_final/eligibility.json'))['selected'];done=run1[:24]
out={'rule':__doc__.strip(),'n_2021_storms':len(sids),'n_eligible':len(choice),'n_missing':len(sids)-len(choice),
 'missing':sorted(sids-set(choice)),'n_same_time_as_run1_done':sum(1 for s in done if s in choice and choice[s]['same_as_P1_run1']),
 'run1_done_reusable':[s for s in done if s in choice and choice[s]['same_as_P1_run1']],
 'run1_done_need_rerun':[s for s in done if not (s in choice and choice[s]['same_as_P1_run1'])],
 'selected':[choice[s] for s in sorted(choice)]}
json.dump(out,open('count_c1.json','w'),indent=1)
print({k:out[k] for k in ('n_2021_storms','n_eligible','n_missing','n_same_time_as_run1_done')});print('rerun',out['run1_done_need_rerun'])
