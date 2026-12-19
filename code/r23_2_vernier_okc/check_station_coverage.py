"""Metadata-only reproduction of pinned Searchlight window and coverage checks."""
import concurrent.futures as cf
import csv
import ctypes as ct
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import subprocess
from urllib.request import urlopen

REV = '8e10b651894f5166d3c594b48a43c626ffbbd33f'
BASE = 'https://huggingface.co/datasets/allenai/vernier-training/resolve/' + REV + '/'
OE, TER, HR = 'static/oe64.zarr', 'static/terrain.zarr', 'meta/hrrr_forecast.zarr'
STATIONS = Path(__file__).resolve().parents[3] / '22_Lab/06_Logs/a1_lowalt_wind/asos_2022train_2023test_20261014/stations.csv'
VARS = ('elevation', 'slope', 'aspect_earth', 'aspect')
TARGET = {(72, 105), (73, 103)}


def get(path):
    with urlopen(BASE + path, timeout=25) as r:
        return r.read()


def main():
    with cf.ThreadPoolExecutor() as pool:
        md_data, manifest_data = pool.map(get, ('.zmetadata', 'MANIFEST.tsv'))
        md = json.loads(md_data)['metadata']
        manifest = {p: (digest, int(n)) for digest, n, p in (line.split('\t') for line in manifest_data.decode().splitlines()[1:])}
        axis_names = [root + '/' + dim for root in (OE, TER, HR) for dim in ('x', 'y')] + [OE + '/year']
        lib = ct.CDLL('libblosc.so.1')
        decompress = lib.blosc_decompress_ctx
        decompress.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_size_t, ct.c_int]
        def read_axis(key):
            spec = md[key + '/.zarray']; n, c = spec['shape'][0], spec['chunks'][0]
            fmt = {'<f8': '<d', '<i4': '<i'}[spec['dtype']]
            out = []
            for i in range(math.ceil(n / c)):
                path = f'{key}/{i}'; blob = get(path)
                assert (hashlib.sha256(blob).hexdigest(), len(blob)) == manifest[path]
                dst = ct.create_string_buffer(c * struct.calcsize(fmt))
                length = decompress(blob, dst, len(dst), 1)
                assert length > 0, path
                out += [x for (x,) in struct.iter_unpack(fmt, dst.raw[:length])]
            return out[:n]
        grids = dict(zip(axis_names, pool.map(read_axis, axis_names)))
    stations = list(csv.DictReader(STATIONS.open()))
    inp = ''.join(f"{s['lon']} {s['lat']}\n" for s in stations)
    p = subprocess.run(['proj', '-f', '%.9f', '+proj=lcc', '+lat_0=38.5', '+lon_0=-97.5', '+lat_1=38.5', '+lat_2=38.5', '+R=6371229', '+units=m'], input=inp, text=True, capture_output=True, check=True)
    points = [tuple(map(float, s.split())) for s in p.stdout.splitlines()]
    assert len(points) == len(stations) == 12
    fine = [min(grids[TER+'/'+d])-50 for d in 'xy']; coarse = [min(grids[HR+'/'+d]) for d in 'xy']
    assert all(abs(sorted(grids[HR+'/'+d])[1]-coarse[i]-3000)<0.1 for i,d in enumerate('xy'))
    anchor = [f + round((c + 6000 - 7200 - f)/100)*100 for f,c in zip(fine,coarse)]

    def windows(lo, hi):
        origin = [a + math.floor((l-a)/800+1e-8)*800 for l,a in zip(lo,anchor)]
        size = max(math.ceil((h-o)/800-1e-8) for h,o in zip(hi,origin))*8
        right, top = [o+size*100 for o in origin]
        edges = [c-1500 for c in coarse]
        west = edges[0]+math.floor((origin[0]-edges[0])/3000+1e-9)*3000
        north = edges[1]+math.ceil((top-edges[1])/3000-1e-9)*3000
        west = fine[0]+math.floor((west-fine[0])/100+1e-6)*100
        north = fine[1]+math.ceil((north-fine[1])/100-1e-6)*100
        width = max(240, math.ceil((right-west)/3000-1e-9)*30)*100
        height = max(240, math.ceil((north-origin[1])/3000-1e-9)*30)*100
        marg = 1549
        terrain = ((min(west,origin[0])+50-marg, max(west+width,right)-50+marg),
                   (min(north-height,origin[1])+50-marg, max(north,top)-50+marg))
        def oe_window(i,d):
            low = min(grids[OE+'/'+d]); centre = origin[i]+50*size
            first = low+100*math.floor((centre-low)/100-(size-1)/2+0.5)
            return first-49, first+100*(size-1)+49
        return size, (oe_window(0,'x'),oe_window(1,'y')), terrain

    def chunks(root, name, spans):
        cy,cx = md[f'{root}/{name}/.zarray']['chunks'][-2:]
        cols,rows = [{i//c for i,value in enumerate(grids[root+'/'+d]) if a<=value<=b} for d,c,(a,b) in zip('xy',(cx,cy),spans)]
        assert rows and cols
        return sorted(itertools.product(rows,cols))

    def check(lo, hi):
        size, oe, terrain = windows(lo, hi)
        oe_chunks = chunks(OE,'embedding',oe)
        years = {y:[pair for pair in oe_chunks if f'{OE}/embedding/{grids[OE+"/year"].index(y)}.0.{pair[0]}.{pair[1]}' not in manifest] for y in (2024,2025)}
        terr = {v:chunks(TER,v,terrain) for v in VARS}
        terr_missing = [f'{v}/{r}.{c}' for v in VARS for r,c in terr[v] if f'{TER}/{v}/{r}.{c}' not in manifest]
        return dict(side_px=size, embedding=oe_chunks, known_holes=sorted(TARGET.intersection(oe_chunks)), embedding_missing=years, terrain=terr, terrain_missing=terr_missing)

    old = check([min(p[i] for p in points)-7000 for i in (0,1)], [max(p[i] for p in points)+7000 for i in (0,1)])
    assert old['side_px']==1352 and len(old['embedding'])==42 and set(old['embedding_missing'][2025])==TARGET and not old['terrain_missing'], old
    rows = []
    for s,(x,y) in zip(stations,points):
        tile = check((x-7200,y-7200),(x+7200,y+7200))
        # Even a nearest or bilinear point estimate at the station needs its bracketing native cells.
        def bracket(val,d):
            low=min(grids[OE+'/'+d]); i=math.floor((val-low)/100); return low+i*100, low+(i+1)*100
        point_chunks = chunks(OE,'embedding',(bracket(x,'x'),bracket(y,'y')))
        rows.append(dict(station=s['station'],xy=[x,y], point_embedding=point_chunks,point_known_holes=sorted(TARGET.intersection(point_chunks)),**tile))
    print(json.dumps(dict(manifest_sha256=hashlib.sha256(manifest_data).hexdigest(), source_revision=REV, fine=fine,coarse=coarse,anchor=anchor,original=old,stations=rows),indent=2))


if __name__=='__main__':
    main()
