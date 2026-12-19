from pathlib import Path as P
import hashlib,subprocess,tarfile
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
card=P('EXPERIMENT_CARD.md');text=card.read_text()
with tarfile.open('release.tar','x') as tar:
 for name in 'A000 A090 A180 A270 B090 B225'.split():
  d=P(name);w=d/'worker.py';m=d/'inputs.sha256';c=d/card;old=sha(m);oldw=sha(w);s=w.read_text();a=s.index(' size=sum(',s.index('def publish'));b=s.index('if __name__',a)
  s=s[:a]+''' def gate():assert int(sp.check_output(['df','-B1','--output=avail','/groups/kareem']).split()[-1])>=450000000000
 def fits(files):return int(sp.check_output(['du','-sb',str(root)]).split()[0])+sum(f.stat().st_size for f in files)<98000000 and len(list(root.rglob('*')))+len(files)+8<=100
 files=[f for f in src.rglob('*') if f.is_file()];ok=fits(files)
 if not ok:files=[f for f in files if 'forces' in f.parts or f.name=='status' or f.name.endswith('.log.gz')]
 assert fits(files);gate();dest.mkdir()
 for f in sorted(files,key=lambda f:f.name=='roi.npz'):
  target=dest/f.relative_to(src);gate();target.parent.mkdir(parents=True,exist_ok=True);tmp=target.with_name(target.name+'.part');gate()
  with f.open('rb') as inp,tmp.open('xb') as out:shutil.copyfileobj(inp,out)
  assert tmp.stat().st_size==f.stat().st_size and digest(tmp)==digest(f) and not target.exists();gate();tmp.rename(target)
 assert ok and sha(src)==sha(dest)

'''+s[b:];s=s.replace('name=next(d.name for d in ranks[0].iterdir() if d.name[0].isdigit() and abs(float(d.name)-t)<1e-7)','name=format(t,".12g")');compile(s,str(w),'exec');w.write_text(s);m.write_text(m.read_text().replace(oldw,sha(w)));text=text.replace(old,sha(m));c.write_text(c.read_text().replace(old,sha(m)).replace('机时申请 #a1e45c6c 写盘申请 #c3ec6259','CO-a1e45c6c #c3ec6259-'+name));subprocess.run(['sha256sum','--quiet','-c','inputs.sha256'],cwd=d,check=True);assert sha(m) in c.read_text();print(name,sha(m));tar.add(d,arcname='L26_29_R33_1215a_'+name)
card.write_text(text.replace('机时申请 #a1e45c6c 写盘申请 #c3ec6259','CO-a1e45c6c #c3ec6259 各后缀'))
