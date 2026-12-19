"""Addendum 5 items 1, 8: download the 6 new IGRA stations and the RAP 189-record subsets (by .idx byte ranges). Keeps everything, deletes
nothing. Refuses without --cap; stops if the run directory would exceed the cap or /users free < 30 GB. Ledger: formal2/ledger_fetch.jsonl."""
import sys,json,hashlib,subprocess,shutil,pathlib,datetime as dt,argparse
H=pathlib.Path(__file__).resolve().parent;D=H.parent;sys.path.insert(0,str(H));import rap_adapter as A
ap=argparse.ArgumentParser();ap.add_argument('--cap',type=float,required=True);a=ap.parse_args()
EST=json.load(open(D/'formal/estimate_1.json'));EV=json.load(open(H/'events_formal.json'));LED=H/'ledger_fetch.jsonl';RAP=H/'rap';RAP.mkdir(exist_ok=True)
def total(): return sum(f.stat().st_size for f in D.rglob('*') if f.is_file())
def guard(nxt):
    t=total();free=shutil.disk_usage('/users/[用户]').free
    if t+nxt>a.cap or free<30e9: print('STOP total',t,'next',nxt,'cap',a.cap,'free',free,flush=True);sys.exit(3)
def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def log(**k):
    k['time']=dt.datetime.now().strftime('%m-%d %H:%M:%S')
    with LED.open('a') as f: f.write(json.dumps(k,ensure_ascii=False)+'\n')
    print(k,flush=True)
for s,b in EST['_new_igra_station_bytes'].items():
    z=D/'igra'/f'{s}-data.txt.zip'
    if z.exists(): continue
    guard(b);subprocess.run(['curl','-sS','--fail','-m','900','-o',str(z),f'https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/{s}-data.txt.zip'],check=True)
    log(kind='igra',station=s,file=str(z),bytes=z.stat().st_size,expected=b,sha256=sha(z))
U='https://noaa-rap-pds.s3.amazonaws.com/'
for ev,o in EST.items():
    if ev.startswith('_'): continue
    if not o['rap_full_bytes']: log(kind='rap',event=ev,status='删失:无参照',note='AWS 无该时次');continue
    v=dt.datetime.fromisoformat(o['V']);base=f"rap.{v:%Y%m%d}.t{v:%H}z.awp130pgrbf00";out=RAP/f'{base}.sub.grib2';ix=RAP/f'{base}.idx'
    if out.exists(): continue
    guard(o['rap_subset_bytes']+200000)
    if not ix.exists(): subprocess.run(['curl','-sS','--fail','-m','120','-o',str(ix),U+o['rap_key']+'.idx'],check=True)   # r2: reuse kept .idx
    try: sel=A.select_idx(ix.read_text().splitlines(),o['rap_full_bytes'])
    except ValueError as e: log(kind='rap',event=ev,status='删失:记录数不符',error=str(e),idx_sha256=sha(ix));continue
    blocks=[]
    for _,s,e,_ in sel:
        if blocks and s<=blocks[-1][1]+1: blocks[-1][1]=max(blocks[-1][1],e)    # r2: U/V share one byte range
        else: blocks.append([s,e])
    tmp=RAP/f'{base}.part'
    with tmp.open('xb') as f:
        for s,e in blocks: f.write(subprocess.run(['curl','-sS','--fail','-m','120','-r',f'{s}-{e}',U+o['rap_key']],check=True,capture_output=True).stdout)
    want=sum(e-s+1 for s,e in blocks)
    if tmp.stat().st_size!=want: log(kind='rap',event=ev,status='删失:字节数不符',got=tmp.stat().st_size,want=want);continue
    tmp.rename(out);log(kind='rap',event=ev,status='ok',key=o['rap_key'],records=len(sel),ranges=len(blocks),bytes=want,idx_sha256=sha(ix),subset_sha256=sha(out),file=str(out))
print('total',total(),'free',shutil.disk_usage('/users/[用户]').free)
