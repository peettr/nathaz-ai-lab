"""Roster only; no model inference. Consume official CSV bytes on stdin."""
import argparse, collections, csv, datetime as dt, hashlib, io, json, re, sys
from pathlib import Path

EXCLUDE=set('2023wp15 2022wp04 2023wp05 2024wp05 2023wp14 2024wp23 2024wp20 2023wp07 2021wp20 2022wp14 2024wp12 2024wp24'.split())
TEST=set('2022wp16 2023wp03 2023wp06 2023wp09 2023wp11 2024wp03 2024wp11 2024wp14 2024wp25 2024wp27'.split())
SOURCE='https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.WP.list.v04r01.csv'
H=dt.timedelta(hours=6)

def ceil6(t):
    day=t.replace(hour=0,minute=0,second=0,microsecond=0)
    return day+((t-day+H-dt.timedelta(microseconds=1))//H)*H

def num(x):
    try:return float(x)
    except ValueError:return float('-inf')

def t(r):return dt.datetime.fromisoformat(r['ISO_TIME'])

def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True);p.add_argument('--audit',type=Path,required=True); a=p.parse_args()
    raw=sys.stdin.buffer.read(); source_sha=hashlib.sha256(raw).hexdigest()
    if len(raw)<100_000_000:raise ValueError('Incomplete NOAA WP CSV')
    tracks=collections.defaultdict(list)
    for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        if r['SEASON'].strip() in {'2022','2023','2024','2025'} and r['TRACK_TYPE']=='main': tracks[r['SID']].append(r)
    out=[]; dropped=[]; decisions=[]
    for sid,rs in sorted(tracks.items()):
        rs.sort(key=t); usa=[r for r in rs if r['BASIN']=='WP' and r['USA_AGENCY'].strip().lower()=='jtwc_wp']
        mx=max((num(r['USA_WIND']) for r in usa),default=-1)
        if mx<64:continue
        # USA_ATCF_ID WP162022 -> 2022wp16
        ids={m[4:]+m[:4].lower() for r in usa if re.fullmatch(r'WP\d{6}',m:=r['USA_ATCF_ID'].strip())}
        if len(ids)!=1:raise ValueError((sid,sorted(ids)))
        name=next(iter(ids)); cma=[r for r in rs if r['BASIN']=='WP' and num(r['CMA_WIND'])>0 and num(r['CMA_PRES'])>0]
        if name in EXCLUDE or not cma:
            dropped.append(dict(sid=sid,typhoon_id=name,reason='qc' if name in EXCLUDE else 'no_CMA_wind_pressure'));continue
        peak=max(cma,key=lambda r:num(r['CMA_WIND']))  # chronological first on equal peak
        gen=t(rs[0]); desired=t(peak)-12*H; start=ceil6(max(gen,desired)); by_time={t(r):r for r in rs}
        decisions.append(dict(sid=sid,typhoon_id=name,desired=str(desired),genesis=str(gen),start=str(start),peak_ties=sum(num(r['CMA_WIND'])==num(peak['CMA_WIND']) for r in cma)))
        for k in range(5):
            at=start+k*H; seed=by_time.get(at)
            if seed is None:raise ValueError(('missing exact IBTrACS seed',name,at))
            out.append(dict(typhoon_id=name,sid=sid,name=peak['NAME'],init_index=k+1,init_utc=at.strftime('%Y%m%d%H'),seed_lat=float(seed['LAT']),seed_lon=float(seed['LON']),genesis_utc=str(gen),cma_peak_utc=str(t(peak)),cma_peak_kt=num(peak['CMA_WIND']),jtwc_peak_kt=mx))
    out.sort(key=lambda r:(r['typhoon_id'],r['init_index'])); n=len({r['sid'] for r in out})
    assert len(out)==5*n==len({(r['typhoon_id'],r['init_utc']) for r in out})
    with a.out.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]),lineterminator='\n');w.writeheader();w.writerows(out)
    report=dict(source=SOURCE,source_bytes=len(raw),source_sha256=source_sha,roster_sha256=hashlib.sha256(a.out.read_bytes()).hexdigest(),storms=n,launches=len(out),names=[(r['typhoon_id'],r['name']) for r in out if r['init_index']==1],excluded=dropped,decisions=decisions)
    with a.audit.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False)
    print({k:report[k] for k in ('storms','launches','source_sha256','roster_sha256')});print(report['names'])

if __name__=='__main__':main()
