"""Appended after analytic audit definitions (drop its main); alternate psi screen on CRC."""
A,H,B=sp.symbols('A H B', positive=True)
psi=2*z+B*z*z-A*(1+sp.tanh((x-1)/H))*z*(1-z)*sp.exp(-z/(sp.Rational('0.15')+sp.Rational('0.08')*x))
expr=(psi.diff(z),-psi.diff(x)); deriv=lambda f:[f,f.diff(x),f.diff(z),f.diff(x,2),f.diff(x,z),f.diff(z,2)]
vel=sp.lambdify((x,z,A,H,B),list(map(deriv,expr)),'numpy',cse=True)
def vbase(g,p):
 u,w=vel(*g,*p); _,_,k,o=orig(*g);return u,w,k,o
rng=np.random.default_rng(6331); gg=grids(36,False); hh=grids(96,True)
rows=[]; count=0
for vp in [(a,h,b) for a in (.4,.6,.8,1.) for h in (.18,.24,.32,.45,.60,.85) for b in (.8,1.2,1.8,2.5)]:
 vb=vbase(gg,vp); hb=vbase(hh,vp)
 for _ in range(34):
  p=(rng.uniform(.15,2.8),rng.uniform(0,4),rng.uniform(.035,.15),rng.uniform(.01,.9),rng.uniform(.13,.50),rng.uniform(.14,.34),rng.uniform(.06,.25),rng.uniform(.15,1.20))
  count+=1
  if evaluate(gg,vb,p,False)['Rmax']>.8 or evaluate(hh,hb,p,False)['Rmax']>.8:continue
  e=evaluate(gg,vb,p); e['velocity_params']=vp; rows.append(e)
rows.sort(key=lambda r:min(r['ratios']),reverse=True)
fm=grids(128,False); de=grids(256,True)
out=[]
for row in rows[:12]:
 vp=row['velocity_params']; p=row['params']; q=evaluate(fm,vbase(fm,vp),p); q['dense']=evaluate(de,vbase(de,vp),p,False); q['velocity_params']=vp; out.append(q)
print(json.dumps({'tested':count,'sampled_R_gate':len(rows),'validated_finalists':out},indent=2,allow_nan=False))
