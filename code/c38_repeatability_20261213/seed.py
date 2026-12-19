from pathlib import Path as P
import zipfile,tarfile,hashlib,csv,io,json
B=P('06_Logs/voxfix_rerun_20261130_0837/batch23_f73ef7e0')
C=P('../38_Collaborative_Research_Lab/06_Work/C38.2')
R=P(__file__).resolve().parent if '__file__' in globals() else P('06_Logs/c38_repeatability_20261213')
D=dict(zip(['caseA_dx2','caseD','bg1H','bg3H'],zip(['v6/A/batchA_attempt_01_G4','v4/batchD_attempt_08','v2/batch2_attempt_05','condor/retry_9ede6bbb/attempt_812746_0'],['A_dx2','D','BG_1H','BG_3H'],['run_lbm_v3v5/lbm_caseA_dx2_v3.csv','run_caseD/lbm_v4/lbm_caseD_v4.csv','run_lbm_v3v5/lbm_bg1H_v5.csv','run_lbm_v3v5/lbm_bg3H_v5.csv'])))
import subprocess,os,difflib
T=P.home()/'luw_tmp/c38_d846acd1';T.mkdir(exist_ok=True,parents=True)
hashes=set()
H=P.home()/'luw_tmp/voxfix_f73ef7e0'
for k,path in zip(D,[H/'v6/A/payload_A.tar.gz',H/'v4/payload_D.tar.gz',H/'v2/payload_2.tar.gz',B/'condor/retry_9ede6bbb/payload_3H.tar.gz']):
 d,n,c=D[k];t=tarfile.open(path);u=tarfile.open(fileobj=t.extractfile('payload/source.tar.gz'));raw=u.extractfile(next(i for i in u.getnames() if i.endswith('setup.cpp'))).read();s=raw.decode().splitlines();v=tarfile.open(fileobj=t.extractfile('payload/'+n+'.tar.gz'));deck=v.extractfile(next(i for i in v.getnames() if i.endswith('conf.luwpf'))).read()
 hashes.add(hashlib.sha256(raw).hexdigest());assert b'vk_inlet_seed' not in deck
 print(k,path,hashlib.sha256(path.read_bytes()).hexdigest(),hashlib.sha256(raw).hexdigest(),flush=True)
 for rep in range(1,6):
  var=deck+b'vk_inlet_seed = '+str(100+rep).encode()+b'\n';assert deck.endswith(b'\n');(T/f'{k}_rep{rep}.luwpf').write_bytes(var)
  (R/f'{k}_rep{rep}.diff').write_bytes(b''.join(difflib.diff_bytes(difflib.unified_diff,deck.splitlines(True),var.splitlines(True),b'published',f'{k}_rep{rep}'.encode())))
assert len(hashes)==1
for i in [273,513,869,3174,3183,3773]:print(i,s[i-1],flush=True)
cpp='#include <bits/stdc++.h>\nusing namespace std;void println(const char* s){cerr<<s;} int main(){constexpr float pif=3.1415927f;struct {float L_lbm=50;int nmodes=256;}cfg_;struct VkMode{float kx,ky,kz,phix,phiy,phiz;};vector<VkMode> out_modes;for(auto seed:{100ull,101ull}){\n'+'\n'.join(s[i-1] for i in range(781,836) if i!=830)+'\nfor(int i=0;i<3;i++){auto m=out_modes[i];printf("%llu %d k %.9g %.9g %.9g phi %.9g %.9g %.9g\\n",seed,i,m.kx,m.ky,m.kz,m.phix,m.phiy,m.phiz);}}}'
(T/'probe.cpp').write_text(cpp);subprocess.run(['g++','-std=c++17','probe.cpp','-o','probe'],cwd=T,env=dict(os.environ,TMPDIR=str(T)),check=True);subprocess.run(['./probe'],cwd=T,check=True)
