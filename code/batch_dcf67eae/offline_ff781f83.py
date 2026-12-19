import os,re,csv,difflib,hashlib,subprocess,sys
from pathlib import Path as P
sha=lambda b:hashlib.sha256(b).hexdigest()
t=P('caps_3cc77f9d_v2.csv');assert sha(t.read_bytes())=='87f2f5d27ef61804dfba039ec7d0c4559e8e0306997b65c71082b1e58f65cea8'
rows=list(csv.DictReader(t.open()));out=P('offline_ff781f83');out.mkdir();results=[]
for i in range(61,101):
 root=f'w9_b{i:03}_dcf67eae';src=P('released3cc')/root;dest=out/root;dest.mkdir();r,=[r for r in rows if r['root']==root];cap=int(r['cap_B']);output=int(r['output_B']);files={}
 for line in (src/'inputs_v5.sha256').read_text().splitlines():
  h,n=line.split();b=(src/n).read_bytes();assert sha(b)==h,n;files[n]=b
 name='preflight_46aa038f.py';s=files[name].decode();lines=s.splitlines(True)
 for j in (17,18):
  lines[j],count=re.subn(r'\d+(?=-4096-1[01],251)',"int(os.environ['PILOT_WRITE_CAP'])",lines[j]);assert count==1
 new=''.join(lines);files[name]=new.encode();files['boundary.diff']=''.join(difflib.unified_diff(s.splitlines(True),lines,'old/'+name,'new/'+name)).encode();compile(new,name,'exec')
 sh=files['submit_wave.sh'].decode();gate=files['write_gate.py'].decode();assert re.findall('PILOT_WRITE_CAP=(\d+)',sh)==[str(cap)] and f'>{cap}:' in gate and f'>{output}:' in gate
 files['EXPERIMENT_CARD.md']+=f'\n#ff781f83 离线边界回归专用，禁止提交。仅自检18、19行读PILOT_WRITE_CAP；{cap}/{output} B；自检SHA256 {sha(files[name])}，见boundary.diff及offline.txt。\n'.encode()
 for n,b in files.items():(dest/n).write_bytes(b)
 subprocess.run(['bash','-n','submit_wave.sh'],cwd=dest,check=True)
 code='import os\n'+new[new.index('from write_gate import'):new.index('binary_check();')];log=subprocess.check_output([sys.executable,'-B','-c',code],cwd=dest,env=dict(os.environ,PILOT_WRITE_CAP=str(cap)),text=True);assert 'verified' in log
 files['offline.txt']=f'{root} caps CSV={cap} gate={cap} launcher={cap} fixture=env:{cap} output={output} equality PASS; +1 byte cap; item cap; space floor PASS; not a solver run\n{log}'.encode();(dest/'offline.txt').write_bytes(files['offline.txt']);m='inputs_v5.sha256';(dest/m).write_text(''.join(sha(b)+'  '+n+'\n' for n,b in files.items()));subprocess.run(['sha256sum','--quiet','-c',m],cwd=dest,check=True);results.append([root,cap,output,'PASS',sha((dest/m).read_bytes())])
with (out/'checks.csv').open('x') as f:csv.writer(f).writerows([['root','cap_B','output_B','boundary_only','manifest_sha256']]+results)
print(len(results),sum(x[1] for x in results),len(set(x[0] for x in results)))
