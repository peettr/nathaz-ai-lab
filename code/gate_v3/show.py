import json,glob,sys
d=json.load(open(sys.argv[1]))
print(d['section_pass'],d['gate_pass'])
for s,c in d['cells'].items():
    for k,v in c.items():
        print(s,k, 'PASS' if v['pass'] else 'FAIL', f"{v['script']:.4f} {v['truth']:.4f} {100*v['rel']:.3f}%" if 'script' in v else (v.get('status'),v.get('detail'),str(v.get('error'))[-300:] if v.get('error') else ''))
for k,v in d['report'].items(): print('R',k,json.dumps(v)[:800])
for k in d:
    if k.startswith('error'): print(k,d[k][-800:])
