import json,glob,os,collections
R='/groups/kareem/[用户]/WRF/petw_runs/lab_K_gc37x/'
os.chdir(R)
def walk(o,a):
    if isinstance(o,dict):
        p=next((o[k] for k in o if k in('path','file','src','grib','abs_path','relpath','relative_path') and isinstance(o[k],str)),None)
        b=next((o[k] for k in o if k in('bytes','size','size_bytes','nbytes') and isinstance(o[k],int)),None)
        if p and b is not None:a.append((p,b))
        for k in o:walk(o[k],a)
    elif isinstance(o,list):
        for x in o:walk(x,a)
for d in('inputs_N8N9N10_v1','inputs_N1N3N4_v1'):
    tot={};n=0
    for f in sorted(glob.glob(d+'/*GRIB_CLEANUP*.json')):
        a=[];j=json.load(open(f));walk(j,a);n+=1;s=dict(a)
        print(os.path.basename(f),len(s),sum(s.values()), '' if s else list(j)[:8] if isinstance(j,dict) else 'list')
        tot.update(s)
    print('DEDUP',d,n,len(tot),sum(tot.values()))
    print(' still_there',sum(os.path.exists(p if p[0]=='/' else os.path.join(d,p)) for p in tot)); print(' ex',list(tot)[:1])
for f in sorted(glob.glob('runs_b1/CLEANUP_*.list')):
    L=[x.strip() for x in open(f) if x.strip()]
    z=0;s=f[:-5]+'.sizes'
    if os.path.exists(s):z=sum(int(x.split()[4]) for x in open(s) if len(x.split())>6 and x.split()[4].isdigit())
    print(f,len(L),'sizes_sum',z,'exist',sum(os.path.lexists(x) for x in L),'rmlog',os.path.exists(f[:-5]+'.rmlog'))
for d in('prep_N8_24h_v1_r3','prep_N9_24h_v2','prep_N10_24h_v2'):
    j=json.load(open('runs_b2/%s/CLEANUP_MANIFEST.json'%d));ino={x['inode']:x['bytes'] for x in j}
    print(d,len(j),sum(x['bytes'] for x in j),'unique_inode',sum(ino.values()),'exist',sum(os.path.lexists(x['path']) for x in j))
print(os.listdir('/groups/kareem/[用户]/.snapshot'))
