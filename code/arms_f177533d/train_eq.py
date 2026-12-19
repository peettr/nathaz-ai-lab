from bench import *
# import only; no training without separate authorization
def fit(file,digest,name,seed,epochs,batch,folder,resume=None):
 checked(Path(file).absolute(),digest);ds=data(file,False,name=='B1');torch.manual_seed(seed);model=Arm(name).to(D);opt=torch.optim.AdamW(model.parameters(),lr=.003);start=0;cfg=(digest,name,seed,epochs,batch);root=Path(folder);root.mkdir(exist_ok=True)
 if resume:
  ck=torch.load(resume,map_location=D,weights_only=True);assert ck['cfg']==cfg;model.load_state_dict(ck['m']);opt.load_state_dict(ck['o']);start=ck['epoch']
 def batches(split,rng):
  groups=collections.defaultdict(list)
  for a in ds.values():
   if a[-1]['split']==split:groups[len(a[0])].append(a)
  allb=[]
  for v in groups.values():rng.shuffle(v);allb.extend(v[i:i+batch] for i in range(0,len(v),batch))
  rng.shuffle(allb);return allb
 for ep in range(start,epochs):
  rng=random.Random(seed+ep);model.train()
  for rows in batches('train',rng):step(model,opt,rows)
  model.eval();scores=collections.defaultdict(list)
  with torch.no_grad():
   for rows in batches('validation',rng):
    g,x,y,r=stack(rows);n=g.shape[1];z=model(g,x,r)[:,:,n:2*n].abs().amax(1).cpu().numpy()
    for a,row in zip(z,r):
     ref=np.asarray(row['peak_native']);assert (ref>0).all();scores[row['frame']].append(float(np.median(abs(a*json.load(open(file))['scales']['EQ'][1]/ref-1))))
  assert len(scores)==20 and all(len(v)==10 for v in scores.values());metric=float(np.median([np.median(v) for v in scores.values()]));assert np.isfinite(metric)
  with (root/f'epoch{ep+1}.json').open('x') as f:json.dump(dict(epoch=ep+1,main=metric,rows=scores),f)
  with (root/f'epoch{ep+1}.pt').open('xb') as f:torch.save(dict(cfg=cfg,m=model.state_dict(),o=opt.state_dict(),epoch=ep+1,metric=metric),f)
