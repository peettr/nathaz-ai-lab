"""审查 690f84ee 核查：第四批锚点 ±3 h 窗与前三批窗、及第四批内部的时间重叠；前三批 <200 B 文件中有无数据行。
用法: python3 -I s3a_r6_overlap.py <s3a_dir> <out.json>"""
import sys,os,glob,csv,json,datetime as dt,collections
S=sys.argv[1];F='%Y-%m-%d %H:%M';old=collections.defaultdict(list);small_with_rows=0;small=0
for d in ('asos1min','asos1min_r4','asos1min_r5','asos1min_r6'):
    for p in glob.glob(os.path.join(S,d,'TS_*.csv')):
        s=p.rsplit('_',1)[1][:-4];rows=list(csv.DictReader(open(p)))
        if os.path.getsize(p)<200:
            small+=1;small_with_rows+=bool(rows)
        if rows:
            t=[dt.datetime.strptime(r['valid(UTC)'],F) for r in rows];old[s].append((min(t),max(t)))
ev=[(r['station'],dt.datetime.strptime(r['utc'][:16].replace('T',' '),F)) for r in csv.DictReader(open(os.path.join(S,'events_r7.csv')))]
h3=dt.timedelta(hours=3);ov_old=0;ov_old_cross=0
for s,a in ev:
    if any(a-h3<=e and a+h3>=b for b,e in old.get(s,[])):
        ov_old+=1;ov_old_cross+=1
by=collections.defaultdict(list)
for s,a in ev:by[s].append(a)
ov_int=sum(1 for s,L in by.items() for i in range(len(L)) for j in range(i+1,len(L)) if abs((L[i]-L[j]).total_seconds())<6*3600)
hr=collections.Counter(a.hour for s,a in ev)
out=dict(r7_events=len(ev),overlap_with_prev_batches=ov_old,within_r7_pairs_overlapping=ov_int,
 prev_small_files=small,prev_small_files_with_rows=small_with_rows,anchor_hour_utc=dict(sorted(hr.items())),
 anchors_00_03utc=sum(v for k,v in hr.items() if k<3),anchors_21_24utc=sum(v for k,v in hr.items() if k>=21))
print(out);json.dump(out,open(sys.argv[2],'w'),indent=1)
