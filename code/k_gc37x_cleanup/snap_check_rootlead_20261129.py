import json,glob,os
G='/groups/kareem/';R=G+'[用户]/WRF/petw_runs/lab_K_gc37x/'
os.chdir(R);S={}
for d in('inputs_N8N9N10_v1','inputs_N1N3N4_v1'):
    t={}
    def w(o):
        if isinstance(o,dict):
            p=next((o[k] for k in('path','file','src','grib','abs_path') if isinstance(o.get(k),str)),None)
            b=next((o[k] for k in('bytes','size','size_bytes') if isinstance(o.get(k),int)),None)
            if p and b is not None:t[p]=b
            for x in o.values():w(x)
        elif isinstance(o,list):
            for x in o:w(x)
    for f in glob.glob(d+'/*GRIB_CLEANUP*.json'):w(json.load(open(f)))
    S[d]=list(t)
for f in glob.glob('runs_b1/CLEANUP_*.list'):S[f]=[x.strip() for x in open(f) if x.strip()]
for d in glob.glob('runs_b2/prep_*/CLEANUP_MANIFEST.json'):S[d]=[x['path'] for x in json.load(open(d))]
for n in sorted(os.listdir('/groups/kareem/[用户]/.snapshot')):
    B='/groups/kareem/[用户]/.snapshot/%s/'%n
    print(n,'base',os.path.isdir(B+'WRF/petw_runs/lab_K_gc37x'))
    for k,L in sorted(S.items()):
        h=0
        for p in L:
            q=p if p[0]=='/' else R+p
            h+=os.path.lexists(B+os.path.relpath(q,G+'[用户]'))
        print('  ',k,h,'/',len(L))
