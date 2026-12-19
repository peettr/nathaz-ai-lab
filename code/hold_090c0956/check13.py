import tarfile,re,collections,pathlib
for r,t in [('r1','377.17894324961287'),('r3','377.178943249612871')]:
 d=pathlib.Path(r+'_v4'); fs='U UMean UPrime2Mean U_0 nuTilda nuTilda_0 nut p pMean pPrime2Mean phi phi_0 uniform/cumulativeContErr uniform/functionObjects/functionObjectProperties uniform/time'.split()
 with tarfile.open(d/'read1_latest_checkpoint.tar') as a:
  c=collections.Counter(m.name for m in a if m.isfile() and m.size)
  for i in range(48):
   p=f'processor{i}/{t}/';assert all(c[p+f]==1 for f in fs)
   v=re.findall(rb'totalTime\s+([^;]+);',a.extractfile(p+fs[-2]).read()); assert len(v)==2 and v[0]==v[1] and abs(float(v[0])-15/0.13459903841979137)<0.002,v
   if i==0: ref=v
   assert v==ref
  print(r,t,len(fs),'x48 OK',v,[n for n in c if 'postProcessing' in n][:8]);print((d/'read1_01.steps.json').read_text()[-350:])
