"""Diagnostic load scales on this model's free equation space (N and N·m, solver units)."""
import numpy as np

class Trace:
    def __init__(self, ops, graph, vals, kind, dt):
        self.ops, self.graph, self.vals, self.kind, self.dt = ops, graph, np.asarray(vals), kind, dt
        self.rows=np.empty((4*(len(vals)-1),4),dtype='<f8'); self.n=0

    def add(self, rhs):
        ops,g=self.ops,self.graph
        if not self.n:
            # Model masses are diagonal and translational only; no element mass.
            # EqualDOF slaves contribute to their master's equation.
            def eq(j,d):
                i,k=g['aliases'].get((j,d),(j,d)); return ops.nodeDOFs(i)[k]
            self.mass=[(eq(j,d),j,d+1,float(m[d])) for j,m in g['masses'].items() for d in range(3) if m[d] and eq(j,d)>=0]
            self.eqsize=rhs.size
            if any(q>=self.eqsize for q,*_ in self.mass): raise ValueError('mass equation out of range')
            self.force=np.zeros((self.eqsize,1 if self.kind=='EQ' else len(g['floors'])))
            if self.kind=='EQ':
                for q,j,d,m in self.mass:
                    if d==1:self.force[q,0]-=m
            else:
                for k,items in g['floors'].items():
                    for j,_ in items:
                        q=eq(j,0)
                        if q>=0:self.force[q,k-1]+=g['weights'][j]
            if not np.any(self.force): raise ValueError('empty applied load map')
            self.gram=[邮箱]
        t=ops.getTime(); p=min(max(t/self.dt,0.),len(self.vals)-1); lo=int(p); hi=min(lo+1,len(self.vals)-1)
        # OpenSees Path uses linear interpolation and -useLast.
        v=np.atleast_1d((1-(p-lo))*self.vals[lo]+(p-lo)*self.vals[hi]); ext=float(np.sqrt(max(0.,[邮箱]@v)))
        # Read each node once, then assemble aliased contributions before norm.
        acc={j:ops.nodeAccel(j) for j in dict.fromkeys(j for _,j,_,_ in self.mass)}
        inertia=np.zeros(self.eqsize)
        for q,j,d,m in self.mass: inertia[q]+=m*acc[j][d-1]
        self.rows[self.n]=t,np.linalg.norm(rhs),ext,np.linalg.norm(inertia); self.n+=1

    def finish(self,path):
        x=self.rows[:self.n]; np.save(path,x,allow_pickle=False)
        def summarize(d):
            ok=d>0; y=x[ok,1]/d[ok]
            return dict(count=len(y),zero=int((~ok).sum()),p50=float(np.quantile(y,.5)) if len(y) else None,p95=float(np.quantile(y,.95)) if len(y) else None,max=float(y.max()) if len(y) else None,above_1pct=int((y>.01).sum()))
        return dict(external=summarize(x[:,2]),inertial=summarize(x[:,3]),samples=self.n)
