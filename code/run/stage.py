from pathlib import Path
import hashlib,tarfile,shutil,json,io,sys
P=Path(__file__).resolve().parent
O=Path.home()/'luw_tmp/voxfix_f73ef7e0/v6/A'
A=P.parents[1]/'voxfix_rerun_20261130_0837/batch23_f73ef7e0/v6/A'
def sha(b):return hashlib.sha256(b).hexdigest()
def sub(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
seal=json.loads((A/'PREFLIGHT_SEAL.json').read_text())
raw=(O/'payload_A.tar.gz').read_bytes(); assert sha(raw)==seal['payload_A.tar.gz']
(P/'payload_A.tar.gz').open('xb').write(raw)
with tarfile.open(fileobj=io.BytesIO(raw)) as t:
    s=t.extractfile('payload/worker.py').read(); m=t.extractfile('payload/MANIFEST.json').read()
assert sha(s)=='70cf801c668c5e9615742e0ecc4e95f6bef12d139702fa24e7bb8f4a0d40029c' and sha(m)==seal['payload/MANIFEST.json']
(P/'MANIFEST.json').open('xb').write(m)
s=s.decode()
s=sub(s,'from extract_batch import extract','from extract_batch import extract\nfrom export3d import produce')
s=sub(s,"        assert 'A100' in (ev/'device.log').read_text()",'''        gpu=(ev/'device.log').read_text().strip(); expect=os.environ['LUW_EXPECT_GPU']; mem=int(gpu.rsplit(',',1)[1].split()[0]); assert mem>=39000 and ((expect=='A100' and 'A100' in gpu) or (expect=='G4' and 'RTX PRO 6000' in gpu and 'Blackwell' in gpu)),gpu''')
s=sub(s,"'A_dx2':810,'A_dx4':110","'A_dx2':315,'A_dx4':60")
s=sub(s,'SHARED=420','SHARED=170')
s=sub(s,"time.time()+200","time.time()+50")
s=sub(s,"time.time()+80","time.time()+35")
s=sub(s,'120+sum(WALL[c]+80 for c in cases[ix:])','sum(WALL[c]+(110 if c==\'A_dx2\' else 25) for c in cases[ix:])')
s=sub(s,'deadline-100,time.time()+slots[k]',"deadline-(110 if k=='A_dx2' else 25),time.time()+slots[k]")
s=sub(s,"            products=[d/f'{k}_pointvalues.csv'", "            manifest=produce(k,d,files[0],info,meta,ev); files[0].unlink()\n            products=[manifest,d/f'{k}_pointvalues.csv'")
s=sub(s,'time.time()<deadline-45','time.time()<deadline')
s=sub(s,"        if k=='D' and", "        if not status['ok']:break\n        if k=='D' and")
(P/'worker_runtime.py').open('x').write(s)
print('VERIFIED',seal['payload_A.tar.gz'],sha(m),sha(s.encode()))
