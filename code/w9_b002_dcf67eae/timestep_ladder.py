"""OpenSees transient fallback; never replay a committed substep."""
import math

class SolveFailure(RuntimeError):
    pass

ALGORITHMS=('KrylovNewton','Newton','NewtonLineSearch')

def advance(ops, dt, committed, report):
    start=ops.getTime(); deepest=0
    def attempt(h, depth):
        nonlocal deepest
        t=ops.getTime()
        for idx, algo in enumerate(ALGORITHMS):
            level=idx if depth==0 else depth+2
            deepest=max(deepest,level)
            ops.algorithm(algo)
            rc=ops.analyze(1,h)
            if level or rc:
                count=ops.testIter()
                norms=ops.testNorm()[:max(0,count)]
                report(dict(time=t,dt=h,algorithm=algo,level=level,rc=rc,
                            iterations=count,last_norm=float(norms[-1]) if len(norms) and math.isfinite(norms[-1]) else None))
            if not rc:
                if not math.isclose(ops.getTime(),t+h,rel_tol=0,abs_tol=1e-8):
                    raise RuntimeError('committed time mismatch')
                committed()
                return
            if not math.isclose(ops.getTime(),t,rel_tol=0,abs_tol=1e-8):
                raise RuntimeError('failed trial did not revert time')
        if depth==2: raise SolveFailure(f'quarter-step failed at t={t:.9f}')
        attempt(h/2,depth+1)
        attempt(h/2,depth+1)
    try:
        attempt(dt,0)
    finally:
        ops.algorithm(ALGORITHMS[0])
    if not math.isclose(ops.getTime(),start+dt,rel_tol=0,abs_tol=1e-8):
        raise RuntimeError('nominal time mismatch')
    return deepest
