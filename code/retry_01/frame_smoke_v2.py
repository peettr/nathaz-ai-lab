#!/usr/bin/env python3
"""F001 only, internal diagnostic. No output arrays or source load rows are exported."""
import csv
import hashlib
import json
import math
import random
import statistics
import time
from pathlib import Path

from frame_period_v1 import assemble, ops

DT = .002
G = 9.80665
WIND_SHA = '2f8bf5fbe9b7e149a42bbb8e6a7f08e54a55e6a224b333b8852944b357ba4172'


def wind():
    path = Path('floor_loads.csv')
    if hashlib.sha256(path.read_bytes()).hexdigest() != WIND_SHA:
        raise ValueError('wind source SHA mismatch')
    with path.open(newline='') as f:
        data = []
        for i, row in enumerate(csv.DictReader(f)):
            if abs(float(row['time']) - i/500) > 1e-9:
                raise ValueError('wind clock mismatch')
            data.append([sum(float(row[f'L{j}_Fx_N']) for j in (2*k+1, 2*k+2)) for k in range(5)])
    if len(data) != 60000 or not all(math.isfinite(x) for r in data for x in r):
        raise ValueError('wind coverage or finite-value gate failed')
    lt = (17.5/.9)*(8.582/30)
    lf = (30/8.582)**2*(6/.225)
    last = round(600/DT)
    result = [[] for _ in range(5)]
    for i in range(last+1):
        s = i*DT*500/lt
        j = int(s)
        for k in range(5):
            result[k].append(lf*(data[j][k]+(s-j)*(data[j+1][k]-data[j][k])))
    return result, {'time_scale':lt,'force_scale':lf,'source_duration_scaled_s':59999/500*lt,'case':'measured_0deg_scaled'}


def spectral(a, p):
    w = 2*math.pi/p
    k, c = w*w, .10*w
    ken = k+4/DT**2+2*c/DT
    u = v = peak = 0.
    acc = -a[0]
    for ground in a[1:]:
        prev = u
        u = (-ground + (4*u/DT**2+4*v/DT+acc) + c*(2*u/DT+v))/ken
        v, acc = 2*(u-prev)/DT-v, 4*(u-prev)/DT**2-4*v/DT-acc
        peak = max(peak, abs(u))
    return peak*k


def earthquake():
    rng = random.Random(263301)
    ps = [.10 + .96*i/32 for i in range(33)]
    target = [G*(.4+.6*p/.12 if p<.12 else min(1., .6/p)) for p in ps]
    # White-noise driven oscillator filter bank, followed by a 5/20/5 s envelope.
    # Iteratively weight the bands using pseudo-acceleration spectrum mismatch.
    n = round(30/DT)
    white = [rng.gauss(0,1) for _ in range(n+1)]
    env = [max(0.,min(1.,i*DT/5.,(30.-i*DT)/5.)) for i in range(n+1)]
    bands = []
    for p in ps:
        w = 2*math.pi/p
        r = math.exp(-.12*w*DT)
        ar = 2*r*math.cos(w*DT)
        b = []
        x = y = 0.
        for sample in white:
            x,y = sample+ar*x-r*r*y,x
            b.append(x)
        rms = math.sqrt(sum(x*x for x in b)/len(b))
        bands.append([x/rms for x in b])
    weights = [1. for _ in ps]
    for _ in range(4):
        a = [env[i]*sum(w*x[i] for w,x in zip(weights,bands)) for i in range(n+1)]
        ratios = [spectral(a,p)/s for p,s in zip(ps,target)]
        weights = [w*min(3.,max(.3,1/r))**.5 for w,r in zip(weights,ratios)]
    # Fit average spectrum in the approved band and retain all pointwise ratios.
    mean = statistics.mean(ratios)
    a = [x/mean for x in a]
    ratios = [spectral(a,p)/s for p,s in zip(ps,target)]
    avg = statistics.mean(ratios)
    if not .9 <= avg <= 1.3:
        raise RuntimeError(f'spectrum ratio gate: {avg}')
    return a + [0.]*round(10/DT), {'periods_s':ps,'ratios':ratios,'mean_ratio':avg,'pga_m_s2':max(abs(x) for x in a),'seed':263301,'forcing_s':30,'response_s':40,'damping_ratio':.05}


def run(kind, values, scale, factor, nonlinear):
    model = assemble(inertia_scale=scale,yielding=nonlinear,yield_factor=factor)
    if DT > min(model['periods_s'])/20:
        raise ValueError(f'dt violates first-three-mode gate: {model["periods_s"]}')
    w1, _, w3 = [2*math.pi/p for p in model['periods_s']]
    beta = .04/(w1+w3)
    ops.rayleigh(beta*w1*w3,0.,beta,0.)
    if kind == 'EQ':
        ops.timeSeries('Path',1,'-dt',DT,'-values',*values)
        ops.pattern('UniformExcitation',1,1,'-accel',1)
        n = len(values)-1
    else:
        for j, series in enumerate(values,1):
            ops.timeSeries('Path',j,'-dt',DT,'-values',*series)
            ops.pattern('Plain',j,j)
            for column in range(2):
                ops.load(1000+10*j+column,.5,0.,0.)
        n = len(values[0])-1
    ops.constraints('Transformation')
    ops.numberer('RCM')
    ops.system('BandGeneral')
    ops.test('NormDispIncr',1.e-7,30)
    ops.algorithm('Newton')
    ops.integrator('Newmark',.5,.25)
    ops.analysis('Transient')
    hinges = model['hinges']
    peaks = [0.]*len(hinges)
    first_yield = [None]*len(hinges)
    tip = 0.
    start = time.monotonic()
    for i in range(n):
        rc = ops.analyze(1,DT)
        if rc:
            raise RuntimeError(f'{kind} nonlinear={nonlinear} factor={factor} step={i+1}/{n} analyze={rc}')
        u = ops.nodeDisp(model['tip_node'],1)
        if not math.isfinite(u):
            raise RuntimeError(f'{kind}: nonfinite tip at step {i+1}')
        tip = max(tip,abs(u))
        for j,(a,b,th) in enumerate(hinges):
            rot = abs(ops.nodeDisp(a,3)-ops.nodeDisp(b,3))
            if not math.isfinite(rot):
                raise RuntimeError(f'{kind}: nonfinite hinge at step {i+1}')
            peaks[j] = max(peaks[j],rot)
            if nonlinear and first_yield[j] is None and rot>th:
                first_yield[j]=(i+1)*DT
    return {'seconds_wall':time.monotonic()-start,'dt_s':DT,'steps':n,'last_time_s':ops.getTime(),
            'factor':factor,'peak_tip_m':tip,'peak_hinge_rad':peaks,
            'mu_by_hinge':[q/h[2] for q,h in zip(peaks,hinges)] if nonlinear else None,
            'first_yield_s_by_hinge':first_yield,'yield_moment_Nm':model['yield_moment_Nm'],'hinge_nodes':[h[:2] for h in hinges]}


def main():
    res = {'status':'failed','geometry':'F001','scope':'no tower or B0','trials':[]}
    with Path('frame_smoke_v2.json').open('x') as out:
        try:
            initial = assemble()['periods_s'][0]
            scale = (initial/.5)**2
            cal = assemble(inertia_scale=scale)
            period = cal['periods_s'][0]
            res.update(T1_before=initial,T1_after=period,I_scale=scale,periods_after=cal['periods_s'])
            if abs(period/.5-1) > .2:
                raise RuntimeError('period gate failed')
            w, res['wind'] = wind()
            a, res['earthquake'] = earthquake()
            eq = res['EQ_linear'] = run('EQ',a,scale,1.,False)
            factor = statistics.median(eq['peak_hinge_rad'])/(3.*3e8/2e10)
            if not math.isfinite(factor) or factor<=0:
                raise RuntimeError('invalid initial yield coefficient')
            tried = set()
            for _ in range(10):
                key = round(factor,12)
                if key in tried:
                    break
                tried.add(key)
                try:
                    eqnl = run('EQ',a,scale,factor,True)
                except RuntimeError as exc:
                    res['trials'].append({'factor':factor,'error':str(exc)})
                    factor *= 1.5
                    continue
                mu = statistics.median(eqnl['mu_by_hinge'])
                eqnl['mu_median'] = mu
                res['trials'].append(eqnl)
                if 2. <= mu <= 4.:
                    res.update(EQ_nonlinear=eqnl,yield_factor_frozen=factor)
                    break
                factor *= min(2.,max(.5,math.sqrt(max(mu,.01)/3.)))
            if 'yield_factor_frozen' not in res:
                raise RuntimeError('mu gate failed: no median in [2,4] after at most 10 trials')
            res['wind_linear'] = run('wind',w,scale,factor,False)
            res['wind_nonlinear'] = run('wind',w,scale,factor,True)
            res['status'] = 'completed'
        except Exception as exc:
            res['error'] = str(exc)
            raise
        finally:
            json.dump(res,out,indent=2,allow_nan=False)
            out.write('\n')
            ops.wipe()


if __name__ == '__main__':
    main()
