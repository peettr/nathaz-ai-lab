"""Preparation adapter: bind only to the audited pilot simulate() anchors."""
ALGORITHMS = ('Newton', 'NewtonLineSearch', 'KrylovNewton')


def adapt(source):
    edits = (
        ('damper=None,keep=False):', 'damper=None,keep=False,step_dt=None,observe=None):'),
        ('    t0=time.monotonic();', '    step_dt=DT if step_dt is None else step_dt\n    t0=time.monotonic();'),
        ("ops.uniaxialMaterial('Viscous',tag,damper['c'],damper['alpha'])",
         "ops.uniaxialMaterial('ViscousDamper',tag,damper['K'],damper['c'],damper['alpha'])"),
        ("ops.test('NormDispIncr',1e-7,30)", "ops.test('NormDispAndUnbalance',1e-7,1e-7,30,0,2)"),
        ('x=np.zeros((len(vals),2*n+1))', 'x=np.zeros((intervals+1,2*n+1))'),
        ('    fixed=sorted(', '    intervals=round((len(vals)-1)*DT/step_dt)\n    fixed=sorted('),
        ('for k in range(1,len(vals)):', 'for k in range(1,intervals+1):'),
        ('ops.analyze(1,DT)', 'ops.analyze(1,step_dt)'),
        ('level=advance(ops,DT,hinge_peak,lambda _:None)', 'level=advance(ops,step_dt,accepted,lambda _:None)'),
        ('    for k in range(1,intervals+1):', '    def accepted():\n        hinge_peak()\n        if observe is not None: observe(ops)\n    for k in range(1,intervals+1):'),
    )
    for old, new in edits:
        if source.count(old) != 1:
            raise ValueError(f'pilot adapter anchor not unique: {old}')
        source = source.replace(old, new)
    compile(source, '<maxwell-adapter>', 'exec')
    return source


def primary_ladder(source, primary):
    """Use selected algorithm first; keep remaining algorithms and substep rules."""
    if primary not in ALGORITHMS:
        raise ValueError(primary)
    old = "ALGORITHMS=('Newton','NewtonLineSearch','KrylovNewton')"
    if source.count(old) != 1:
        raise ValueError('ladder anchor not unique')
    order = (primary,) + tuple(a for a in ALGORITHMS if a != primary)
    source = source.replace(old, f'ALGORITHMS={order!r}')
    compile(source, '<maxwell-ladder>', 'exec')
    return source


def accepted_unbalance(ops):
    """NormDispAndUnbalance::getNorms stores X[0:30], then B[0:30]."""
    import math
    n = ops.testIter()
    values = ops.testNorm()
    if not 1 <= n <= 30 or len(values) != 60:
        raise ValueError(f'unexpected convergence diagnostics: {n}, {len(values)}')
    norm = float(values[30+n-1])
    if not math.isfinite(norm) or norm > 1e-7:
        raise ValueError(f'unacceptable converged force residual: {norm}')
    return norm
