from pathlib import Path as P
import csv,json,tarfile,hashlib,re
D=P('private');D.mkdir();(D/'.nopublish').touch()
A=P('../arms_f177533d');B=P('../m2k3_23109dff');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(A/'private/pilot2.tar')=='3ef8252f5751492f5751fe85b3988cf26f43fccccd9816c4e2f8e277ec86f2bb'
t=tarfile.open(A/'private/pilot2.tar');names=[]
for f in t.getnames():
 if f in ['arms.py','bench.py','pilot.json','private/raw.tar']:continue
 b=t.extractfile(f).read();assert b'rclone' not in b;P(f).open('xb').write(b);names.append(f)
F=json.load(open(B/'frozen.json'));N=F['standardization'];P('normal.py').open('x').write('MU='+repr(N['MU'])+'\nSD='+repr(N['SD'])+'\n');P('arms.py').open('xb').write((B/'fixed.py').read_bytes());names+=['normal.py','arms.py']
C=dict(approval='L26.33-批-20261213-17',sha256={f:sha(P(f)) for f in names},params=dict(M0=118879,M1=118879,M2=118913,B1=118749),backbone='Modal B2',arms=['M0 global max','M1 known groups','M2 3 clusters weak differentiation','B1 CB residual force'],standardization=N,groups159=F['sha256'],temperature=F['temperature'],assign_std=.01,bias=0,EQ_input_rms=.9300055457201973,EQ_output=json.load(open(A/'pilot.json'))['scales']['EQ'],seeds=[1,2,3]);json.dump(C,open('arms.freeze.json','x'),ensure_ascii=False,indent=2)
G={r['geometry_id']:r['split'] for r in csv.DictReader(open('allowed.csv'))};assert len(G)==179 and list(G.values()).count('train')==159 and list(G.values()).count('validation')==20
R=list(csv.DictReader(open('../verifiedCache9c.csv')));assert len(R)==1790 and {(r['frame'],int(r['index'])) for r in R}=={(c,i) for c in G for i in range(10)}
files=set()
for r in R:
 c,s,p,i=r['frame'],r['split'],r['producer'],int(r['index']);assert G[c]==s and r['status']=='PASS' and re.fullmatch('[A-Za-z0-9_]+',p) and r['cache_root'] in ('cache_1ba416ed','eqcache_9c090377');k=f'{c}_EQ_{i:02d}.npy';files.update([p+'/'+k,p+'/'+c+'.json',p+'/run.stdout',r['cache_root']+'/'+s+'/'+k])
(D/'list').open('x').write(''.join(x+'\n' for x in sorted(files)));print(len(files),sha(P('arms.freeze.json')),C['sha256']['arms.py'],C['sha256']['modal.py'])
