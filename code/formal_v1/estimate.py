"""Metadata only: local files, station list, HTTP HEAD, S3 listing, .idx text (not stored)."""
import json,math,subprocess,datetime as dt,pathlib,re,sys
D=pathlib.Path('/users/[用户]/R23.4c_envcheck_v1');G=pathlib.Path('/groups/kareem/[用户]/WRF/petw_runs')
sh=lambda c:subprocess.run(c,shell=True,capture_output=True,text=True).stdout
E=json.load(open(sys.argv[1]));ST=[]
for l in open(D/'igra/igra2-station-list.txt'):
    try: ST.append((l[0:11],float(l[12:20]),float(l[21:30]),*map(int,l[72:].split()[:2])))
    except ValueError: pass
def gc(a,b,c,d):
    a,b,c,d=map(math.radians,(a,b,c,d));x=math.sin((c-a)/2)**2+math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2;return 2*6371.229*math.asin(math.sqrt(x))
NEED=re.compile(r':(HGT|TMP|SPFH|RH|UGRD|VGRD):(\d+) mb:anl|:(PRES|HGT):surface:anl|:(UGRD|VGRD):10 m above ground:anl')
out={};newst={}
for k,e in E.items():
    v=dt.datetime.fromisoformat(e['V']);r=G/e['root'];o=dict(V=e['V'])
    o['driver_files']={f'{arm} {L}':(r/arm/dt.datetime.fromisoformat(t).strftime('%Y%m%d%H')/v.strftime('FILE:%Y-%m-%d_%H')).exists() for arm in('AI','GFS') for L,t in e['t0'].items()}
    st=[s for s in ST if gc(e['lat'],e['lon'],s[1],s[2])<=500 and s[3]<=v.year<=s[4]];o['igra_stations']=[s[0] for s in st]
    o['igra_have']=[s[0] for s in st if (D/'igra'/f'{s[0]}-data.txt.zip').exists()]
    for s in st:
        if s[0] not in o['igra_have'] and s[0] not in newst:
            h=sh(f"curl -sSI -m 20 https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/{s[0]}-data.txt.zip | grep -i content-length | tr -dc 0-9");newst[s[0]]=int(h or 0)
    key=f"rap.{v:%Y%m%d}/rap.t{v:%H}z.awp130pgrbf00.grib2";lst=sh(f"curl -sS -m 20 'https://noaa-rap-pds.s3.amazonaws.com/?list-type=2&prefix={key}'")
    m=re.search(r'<Key>'+re.escape(key)+r'</Key>.*?<Size>(\d+)</Size>',lst);o['rap_key']=key;o['rap_full_bytes']=int(m.group(1)) if m else None
    if m:
        idx=sh(f"curl -sS -m 20 https://noaa-rap-pds.s3.amazonaws.com/{key}.idx").splitlines();off=[int(l.split(':')[1]) for l in idx]+[o['rap_full_bytes']]
        sel=[(i,l) for i,l in enumerate(idx) if NEED.search(l)];o['rap_subset_bytes']=sum(off[i+1]-off[i] for i,_ in sel);o['rap_subset_msgs']=len(sel)
        o['rap_vars']=sorted({l.split(':')[3] for _,l in sel});o['rap_levels_mb']=sorted({int(l.split(':')[4].split()[0]) for _,l in sel if ' mb' in l})
    out[k]=o
out['_new_igra_station_bytes']=newst;out['_new_igra_total']=sum(newst.values())
out['_rap_full_total']=sum(o['rap_full_bytes'] or 0 for k,o in out.items() if not k.startswith('_'));out['_rap_subset_total']=sum(o.get('rap_subset_bytes',0) for k,o in out.items() if not k.startswith('_'))
print(json.dumps(out,indent=1))
