#!/usr/bin/env python3
"""R50.1 spanwise-coarsening test (stage A, Liang Hu 12-01 A1289). Case = O-grid case of make_ogrid.py (same in-plane mesh,
R = 2D, h1 = 0.001D) with NZ spanwise layers, plus output function objects for the stage-A criteria:
surface pressure (patchProbes), shear-layer velocity probes, inlet reference pressure, fieldAverage.
criteria v1.1 (12-01): spanwise row replaced by side mid-points at the 4 sections; purgeWrite 2; fieldAverage restartOnRestart.
usage: make_spanz_case.py <outdir> <NZ> <dmax|dR> <endTime>"""
import os, sys, subprocess, re
out, NZ, ls, tend = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4])
here = os.path.dirname(os.path.abspath(__file__))
subprocess.check_call([sys.executable, os.path.join(here, '..', 'ogrid_20261125', 'make_ogrid.py'), out, '2.0', '0.001', str(NZ)],
                      stdout=subprocess.DEVNULL)
zs4 = [0.5, 1.5, 2.5, 3.5]
pts = []
for z in zs4:                                   # 20 points per face, cell-centre-like stations, 4 spanwise sections
    for k in range(20):
        s = -0.5 + (k + 0.5) / 20
        pts += [(-0.5, s, z), (0.5, s, z), (s, 0.5, z), (s, -0.5, z)]
pts += [(0.0, 0.5, z) for z in zs4] + [(0.0, -0.5, z) for z in zs4]   # side mid-points x=0 at the 4 sections (rho(1D), criteria v1.1)
pts += [(0.5, -0.5 + (k + 0.5) / 20, 2.0) for k in range(20)]   # rear face mid-section (for -Cpb, descriptive)
vel = [(x, sgn * (0.5 + (j + 0.5) / 25), z) for x in (0.0, 0.5) for sgn in (1, -1) for z in (1.0, 3.0) for j in range(25)]
fmt = lambda P: '\n'.join('            (%.6g %.6g %.6g)' % p for p in P)
fo = f"""
    surfaceP
    {{
        type patchProbes; libs (sampling); patches (cylinder); fields (p);
        writeControl runTime; writeInterval 0.04;
        probeLocations
        (
{fmt(pts)}
        );
    }}
    inletP
    {{
        type probes; libs (sampling); fields (p);
        writeControl runTime; writeInterval 0.04;
        probeLocations ( (-4.4 0 2) );
    }}
    shearU
    {{
        type probes; libs (sampling); fields (U);
        writeControl runTime; writeInterval 0.04;
        probeLocations
        (
{fmt(vel)}
        );
    }}
    fieldAvg
    {{
        type fieldAverage; libs (fieldFunctionObjects); writeControl writeTime; restartOnRestart true;
        timeStart 1e9;              // set to the start of the statistics window before that segment is submitted
        fields ( U {{ mean on; prime2Mean on; base time; }} p {{ mean on; prime2Mean on; base time; }} );
    }}
    deltaOut
    {{
        type writeObjects; libs (utilityFunctionObjects); writeControl writeTime; writeOption anyWrite;
        objects ( {'delta "IDDESDeltaPaper.fd"' if ls == 'dR' else 'delta'} );
    }}
"""
cd = os.path.join(out, 'system/controlDict'); c = open(cd).read()
c = c.replace('functions\n{', 'functions\n{' + fo, 1)
c = re.sub(r'endTime\s+[\d.eE+-]+;', f'endTime         {tend};', c)
c = re.sub(r'writeInterval\s+[\d.eE+-]+;', 'writeInterval   40;', c, count=1)
c = re.sub(r'purgeWrite\s+\d+;', 'purgeWrite      2;', c, count=1)
open(cd, 'w').write(c)
if ls == 'dR':
    c = open(cd).read()
    c = c.replace('application     pimpleFoam;', 'application     pimpleFoam;\nlibs ("lib/libDEScoverPaper_f17f4d1.so");')
    open(cd, 'w').write(c)
    tp = os.path.join(out, 'constant/turbulenceProperties'); t = open(tp).read(); hdr = t.split('simulationType')[0]
    open(tp, 'w').write(hdr + """simulationType LES;
LES
{
    LESModel        SpalartAllmarasIDDESPaper;   // author's paper-version SA-IDDES (DEScover f17f4d1), class renamed only
    turbulence      on;
    printCoeffs     on;
    delta           IDDESDeltaPaper;
    IDDESDeltaPaperCoeffs
    {
        Cw          0.15;
        fdLimit     0.01;
        Clim        0.15;
        hmaxOuter   DeltaLiutexTilde;
        DeltaLiutexTildeCoeffs { deltaCoeff 1.035; }
    }
}
""")
print('written', out, 'NZ', NZ, ls, 'surface probes', len(pts), 'velocity probes', len(vel))
