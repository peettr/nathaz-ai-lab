import csv,json
from pathlib import Path
import numpy as np
from modal_probe import modes as old_modes, matrix
from modal_reference_v2 import modes
from frame_linear_graph import build,create_opensees
from assemble_cb_frame import assemble
from instantiate_geometry_v2 import frame
import openseespy.opensees as ops

def compare(g,m):
    create_opensees(ops,g)
    ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('BandGeneral')
    op=np.array(ops.eigen('-genBandArpack',3)); ref=modes(m['K'],m['M_diag'])
    return dict(opensees=op.tolist(),reference=ref.tolist(),relative_pct=(100*abs(op/ref-1)).tolist(),period_s=float(2*np.pi/np.sqrt(ref[0])))

out=[]
for row in csv.DictReader(open('frames.csv')):
    gg=frame(row); u=assemble(build(gg,1.)); t=.1*int(row['floor_count']); old_scale=float((2*np.pi/np.sqrt(old_modes(u['K'],u['M_diag'])[0])/t)**2)
    scale=float((2*np.pi/np.sqrt(modes(u['K'],u['M_diag'])[0])/t)**2)
    def at(s):
        g=build(gg,s); return g,assemble(g)
    g,m=at(old_scale); same=compare(g,m)
    g,m=at(scale); corrected=compare(g,m)
    i=m['M_diag']>0
    item=dict(case=row['geometry_id'],old_scale=old_scale,corrected_scale=scale,same_legacy_scale=same,corrected=corrected,positive_mass_ratio=float(max(m['M_diag'][i])/min(m['M_diag'][i])),target_period_s=t, K=matrix(g,m,'K','Plain',True),M=matrix(g,m,'M','Plain',True))
    out.append(item)
Path('modal_validation_v2.json').write_text(json.dumps(out,indent=2,allow_nan=False))
for r in out:
    print(json.dumps({k:v for k,v in r.items() if k not in ('K','M')}))
assert len(out)==3 and all(max(r['corrected']['relative_pct'])<=1 for r in out)
