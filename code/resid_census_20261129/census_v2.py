# 只读：每个 log 按"求解"切段（Time 回退=新一次求解），报五场首步/末步的首次修正初始残差；跳过 1840417(medium5_C1，规定不读)
import re,glob
B='/groups/kareem/[用户]/R50_2_v2_S0b_20261129/'; FL=['Ux','Uy','Uz','p','nuTilda']
pat=re.compile(r'Solving for (\w+), Initial residual = ([\d.eE+-]+)')
L=[f for d in ['n11a_r2','n11b_r3','n11c','n11d','n11e','s0c_g0','s0c_g0c2'] for f in sorted(glob.glob(B+d+'/cases/*/log.n11'))]
print('| 算例 | 求解# | 末步 | 首步 Ux/Uy/Uz/p/nuT | 末步 Ux/Uy/Uz/p/nuT | 末/首 Ux/Uy/Uz/p/nuT | Minimal residual |')
for f in L:
    if 'medium5' in f: continue
    S=[];t=0;cur={};pr=None;fst=None;mn=None
    def done():
        if pr: S.append((pr[0],fst[1],pr[1],mn))
    for l in open(f,errors='ignore'):
        m=re.match(r'\s*Time = ([\d.]+)',l)
        if m:
            n=float(m[1])
            if len(cur)==5: pr=(t,cur); fst=fst or pr
            if n<t: done();pr=fst=None;mn=None
            t=n;cur={};continue
        m=pat.search(l)
        if m: cur.setdefault(m[1],float(m[2]))
        elif 'Minimal residual' in l: mn=float(l.split()[2])
    if len(cur)==5: pr=(t,cur);fst=fst or pr
    done()
    for i,(tt,a,b,q) in enumerate(S):
        g=lambda v:'/'.join('%.1e'%v[k] for k in FL)
        r='/'.join('%.1e'%(b[k]/a[k]) if a[k] else 'na' for k in FL)
        print('|',f[len(B):].replace('/cases/','/').replace('/log.n11',''),'|',i+1,'|',int(tt),'|',g(a),'|',g(b),'|',r,'|',q,'|')
