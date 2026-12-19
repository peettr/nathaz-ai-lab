#!/usr/bin/env python3
"""Report face-count coverage from snappy's per-face layer field, not thickness %."""
import json, re, sys
from pathlib import Path
PATCHES = ('roof','xneg','xpos','yneg','ypos','bottom','ground')

def block(text, key):
    m = re.search(r'(?:^|[\s{}])"?'+re.escape(key)+r'"?\s*\{', text)
    if m is None: raise ValueError(f'absent block {key}')
    start = m.end(); level = 1
    for j in range(start,len(text)):
        level += (text[j]=='{')-(text[j]=='}')
        if level == 0: return text[start:j]
    raise ValueError(f'unclosed block {key}')

def parse(boundary, field):
    assert re.search(r'\bformat\s+ascii\s*;',field)
    bf=block(field,'boundaryField'); out={}
    for p in PATCHES:
        n=int(re.search(r'\bnFaces\s+(\d+)\s*;',block(boundary,p))[1])
        if n==0:
            out[p]={'faces':0,'coverage':None,'five_layer_fraction':None}; continue
        v=block(bf,p)
        u=re.search(r'\bvalue\s+uniform\s+(\S+?)\s*;',v)
        if u: a=[float(u[1])]*n
        else:
            m=re.search(r'\bvalue\s+nonuniform\s+List<scalar>\s*(\d+)\s*\(([^)]*)\)\s*;',v,re.S)
            if not m or int(m[1])!=n: raise ValueError(f'{p}: absent field or wrong face count')
            a=list(map(float,m[2].split()))
        if len(a)!=n or not all(x in range(6) for x in a): raise ValueError(f'{p}: invalid layer counts')
        counts=[a.count(k) for k in range(6)]
        out[p]={'faces':n,'counts_0_to_5':counts,'coverage':1-counts[0]/n,'five_layer_fraction':counts[5]/n}
    return {'patches':out,'all_nonempty_patches_ge_90pct':all(v['coverage'] is None or v['coverage']>=.9 for v in out.values())}

if __name__=='__main__':
    case=Path(sys.argv[1]); output=Path(sys.argv[2]); paths=list(case.glob('*/nSurfaceLayers'))
    try:
        if len(paths)!=1: raise ValueError(f'expected one nSurfaceLayers field, found {paths}')
        out=parse((case/'constant/polyMesh/boundary').read_text(),paths[0].read_text())
    except (ValueError, TypeError, AssertionError, OSError) as exc:
        output.write_text(json.dumps({'error':str(exc)},indent=2)+'\n'); sys.exit(37)
    output.write_text(json.dumps(out,indent=2)+'\n')
    # Report both any-layer coverage and fully realized five-layer fractions.
    sys.exit(0 if out['all_nonempty_patches_ge_90pct'] else 37)
