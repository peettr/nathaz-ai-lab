"""IoU-only horizontal registration and paired S1 sampling (stdlib, remote VM)."""
import csv, hashlib, json, math, pathlib, struct

def triangles(path):
    b=pathlib.Path(path).read_bytes(); n=struct.unpack_from('<I',b,80)[0]
    assert 84+50*n==len(b),(n,len(b))
    for t in struct.iter_unpack('<12fH',b[84:]):
        yield [tuple(t[i:i+3]) for i in (3,6,9)]

def footprint(stl,z):
    """Horizontal cut of closed STL: side triangles yield boundary segments."""
    segments=[]
    for tr in triangles(stl):
        pts=[]
        for a,b in ((0,1),(1,2),(2,0)):
            v,w=tr[a],tr[b]
            if (v[2]<z<w[2]) or (w[2]<z<v[2]):
                q=(z-v[2])/(w[2]-v[2]);pts.append((v[0]+q*(w[0]-v[0]),v[1]+q*(w[1]-v[1])))
        if len(pts)==2 and math.dist(pts[0],pts[1])>1e-6:segments.append(tuple(pts))
    return segments

def interval_rows(segments,origin,spacing,dims):
    # Half-open y crossings prevent vertices from being double counted.
    ys=[origin[1]+j*spacing[1] for j in range(dims[1])]
    for j,y in enumerate(ys):
        xs=[]
        for (x0,y0),(x1,y1) in segments:
            if (y0<=y<y1) or (y1<=y<y0):xs.append(x0+(y-y0)*(x1-x0)/(y1-y0))
        xs.sort()
        assert len(xs)%2==0,(y,len(xs),xs[:10])
        yield j,list(zip(xs[::2],xs[1::2]))

def labels(segments,o,sp,dims):
    out=set()
    for j,ranges in interval_rows(segments,o,sp,dims):
        for a,b in ranges:
            for i in range(max(0,math.floor((a-o[0])/sp[0])-1), min(dims[0],math.ceil((b-o[0])/sp[0])+2)):
                x=o[0]+i*sp[0]
                if a<x<b:out.add((i,j))
    return out

def components(cells):
    unseen=set(cells);groups=[]
    while unseen:
        seed=unseen.pop();stack=[seed];group={seed}
        while stack:
            x,y=stack.pop()
            for q in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if q in unseen:unseen.remove(q);group.add(q);stack.append(q)
        groups.append(group)
    return sorted(groups,key=lambda g:(min(x for x,y in g),min(y for x,y in g)))

