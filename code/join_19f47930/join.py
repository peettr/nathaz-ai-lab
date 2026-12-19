import sys,tarfile,hashlib,json,pathlib,decimal
D=decimal.Decimal
sha=lambda x:hashlib.sha256(x).hexdigest()
r,t,expected=sys.argv[1:]; cut=D(t); root=pathlib.Path('/groups/kareem/[用户]/R50_1_w2_prod_20261203/A0'); a=root/(r+'_v4')/'read1_latest_checkpoint.tar'; b=root/(r+'_resume_090c0956')/'read1.tar'
assert (b.parent/'run.exitcode').read_text().strip()=='0'
out=dict(cut=t,rule='checkpoint <= cut then final > cut; require byte-identical joined member in final',series={})
for path,h in [(a,expected),(b,(b.parent/'archive.sha256').read_text().split()[0])]:
 d=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):d.update(block)
 assert d.hexdigest()==h;out[str(path)]=h
with tarfile.open(a) as x,tarfile.open(b) as y:
 def names(z):return sorted(m.name for m in z if m.isfile() and m.name.startswith('postProcessing/') and m.name.split('/')[-1] in ['coefficient.dat','p','U','wallShearStress'])
 n=names(x);assert n==names(y) and len(n)==len(set(n))==8
 for name in n:
  old=x.extractfile(name).read(); final=y.extractfile(name).read(); assert final.startswith(old),name
  def rows(buf):return [l for l in buf.splitlines(True) if l.strip() and not l.lstrip().startswith(b'#')]
  left=rows(old);right=rows(final[len(old):]); times=[D(l.split(None,1)[0].decode()) for l in left+right]; k=len(left); lo,hi=times[k-1:k+1]; assert lo<=cut<hi,(name,lo,hi)
  ds=[j-i for i,j in zip(times,times[1:])];assert min(ds)>0
  joined=old+b''.join(right);assert joined==final
  out['series'][name]=dict(left=k,right=len(right),excluded_prefix=k,old_last=str(lo),new_first=str(hi),gap=str(hi-lo),max_dt=str(max(ds)),median_dt=str(sorted(ds)[len(ds)//2]),over_008=sum(v>D('.08') for v in ds),sha256=sha(joined))
print(json.dumps(out,indent=2))
