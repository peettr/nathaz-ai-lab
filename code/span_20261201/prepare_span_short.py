#!/usr/bin/env python3
"""Prepare fresh dictionary copies only; never invokes OpenFOAM."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

SOURCE = {'blockMeshDict': '2b7935732143bdc795d6d8e6d362f8ac8349c88f0b9e3e2044306f925022d72f',
          'controlDict': 'dcef4650c5dd5b5ab7b41449f814ae42e36c5713df00868cb7b9646e60569154'}
GRADES = {'Z2': 40, 'Z3': 20, 'Z4': 10}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def mesh_dict(text, layers):
    pattern = re.compile(r'(^\s*hex\s+\([^\n]+?\)\s*\(\s*)(\d+)\s+(\d+)\s+80(\s*\))', re.M)
    matches = list(pattern.finditer(text))
    if len(matches) != 12 or sum(int(m[2])*int(m[3]) for m in matches)*80 != 6042240:
        raise ValueError('unrecognized source mesh')
    return pattern.sub(lambda m: f'{m[1]}{m[2]} {m[3]} {layers}{m[4]}', text)


def side_points(n, z):
    # Stagger off the exact corners; cosine spacing for the four 20/side rings.
    coords = [(-.5*math.cos(math.pi*(i+.5)/n) if n == 20 else (i+.5)/n-.5) for i in range(n)]
    return [(x,y,z) for flip in (False, True) for wall in (-.5,.5) for s in coords
            for x,y in ([(wall,s)] if flip else [(s,wall)])]


def probe_block(name, typ, fields, points, other=''):
    xyz = '\n'.join('        (%.9g %.9g %.9g)' % p for p in points)
    return f'''    {name}
    {{
        type {typ}; libs (sampling); {other}
        fields ({fields});
        writeControl timeStep; writeInterval 10;
        probeLocations
        (
{xyz}
        );
    }}'''


def control_dict(text):
    base, fx = text.split('functions\n{',1)
    fx = fx.split('    yPlus1',1)[0]
    base = base.replace('startFrom       latestTime;', 'startFrom       startTime;').replace('writeInterval   3.0;', 'writeInterval   6.0;')
    p = sum((side_points(20,z) for z in (.5,1.5,2.5,3.5)), []) + side_points(25,2)
    # 21 samples per line, plus mirrored side for the two-sided statistic.
    u = [(x, sign*(1+i*.05), 2) for x in (0,.5) for sign in (-1,1) for i in range(21)]
    if len(set(p)) != 420 or len(set(u)) != 84:
        raise AssertionError('sampling layout')
    out = base + 'functions\n{' + fx
    out += '\n' + probe_block('surfacePressure','patchProbes','p',p,'patches (cylinder);')
    out += '\n' + probe_block('shearProfiles','probes','U',u,'interpolationScheme cellPoint;')
    out += '''
    iddesShield
    {
        type turbulenceFields; libs (fieldFunctionObjects);
        fields (fd); executeControl writeTime; writeControl writeTime;
    }
    writeDelta
    {
        type writeObjects; libs (utilityFunctionObjects);
        objects (delta); writeOption anyWrite;
        writeControl writeTime;
    }
    meanFields
    {
        type fieldAverage; libs (fieldFunctionObjects);
        timeStart 1;
        executeControl timeStep; executeInterval 1; writeControl writeTime;
        fields (U {mean yes; prime2Mean no; base time;} p {mean yes; prime2Mean no; base time;} nut {mean yes; prime2Mean no; base time;});
    }
}
'''
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source_system', type=Path)
    cli.add_argument('new_root', type=Path)
    args = cli.parse_args()
    originals = {n: (args.source_system/n).read_bytes() for n in SOURCE}
    if any(sha(originals[n]) != digest for n,digest in SOURCE.items()):
        raise ValueError('source byte SHA-256 mismatch')
    products = {g: {'blockMeshDict': mesh_dict(originals['blockMeshDict'].decode(), nz),
                    'controlDict': control_dict(originals['controlDict'].decode())} for g,nz in GRADES.items()}
    args.new_root.mkdir(exist_ok=False)
    summary = {}
    for grade, items in products.items():
        d = args.new_root / grade
        d.mkdir()
        for name, text in items.items():
            (d/name).write_bytes(text.encode())
        nz = GRADES[grade]
        summary[grade] = {'expected_cells': 6042240//80*nz, 'nz': nz, 'dz_over_D': 4/nz,
                          'sha256': {name: sha(s.encode()) for name,s in items.items()}}
    (args.new_root/'assembly.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary))

if __name__ == '__main__':
    main()
