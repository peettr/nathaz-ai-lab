from pathlib import Path
import hashlib,json,tarfile,shutil
D=Path(__file__).resolve().parent; P=D/'payload'; T=D/'source_check'; S=D/'stage'; B=D/'stage_final'; B.mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((P/'MANIFEST.json').read_text()); old=sha(S/'payload_A.tar.gz')
for k in ('A_dx2','A_dx4'):
    t=T/k; f=t/'native_registration.py'; shutil.copyfile(D/'native_registration_v4.py',f)
    with tarfile.open(P/(k+'.tar.gz'),'w:gz',compresslevel=3) as a:a.add(t,arcname=k)
    m['cases'][k]['sha']=sha(P/(k+'.tar.gz')); m['cases'][k]['inputs'][f.name]=sha(f)
(P/'MANIFEST.json').write_text(json.dumps(m,indent=2))
with tarfile.open(B/'payload_A.tar.gz','x:gz',compresslevel=3) as a:a.add(P,arcname='payload')
for p in S.iterdir():
    if p.name not in ('payload_A.tar.gz','node_case_a.py'):shutil.copyfile(p,B/p.name)
s=(S/'node_case_a.py').read_text(); assert s.count(old)==1; (B/'node_case_a.py').write_text(s.replace(old,sha(B/'payload_A.tar.gz')))
print('Final payload SHA',sha(B/'payload_A.tar.gz'))
