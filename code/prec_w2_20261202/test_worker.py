"""Tiny synthetic filesystem test, no OpenFOAM or remote writes."""
from decimal import Decimal
from pathlib import Path
import tempfile
from worker import Driver, FIELDS, checkpoint, checkpoint_members, trace_endpoints, digest


def put(p,s='field\n'):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(s)


def rejects(fn):
    try: fn()
    except RuntimeError: return
    raise AssertionError('incorrectly accepted incomplete or over-budget data')


with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
    w=Path(directory)
    case=w/'case'; case.mkdir()
    for rank in range(2):
        p=case/f'processor{rank}'
        for tm,index in [('40.0000000000',123),('80',456)]:
            for f in FIELDS:
                put(p/tm/f, f'index {index};\n' if f=='uniform/time' else 'field\n')
        for f in ('points','faces','owner','neighbour','boundary','cellProcAddressing','faceProcAddressing','pointProcAddressing','boundaryProcAddressing'):
            put(p/'constant/polyMesh'/f)
        for f in FIELDS[:4]: put(p/'0'/f)
    for f in ('0/U','constant/mesh','system/controlDict','ogrid_design.json'): put(case/f)
    assert checkpoint(case,40,2)[0]=='40.0000000000'
    assert len(checkpoint_members(case,40,2))==10
    assert len(checkpoint_members(case,80,2))==2
    put(case/'processor1/80/uniform/time','index 789;\n')
    rejects(lambda: checkpoint(case,80,2))
    print('checkpoint: exact written spelling, mesh+init+two times, rank index mismatch rejection OK')

    pps={'forceCoeffs1': ['coefficient.dat'],'midCpCf':['p','wallShearStress'],'fourRingCp':['p'],'sideCpV12a':['p'],'correlationCp':['p'],'inletP':['p'],'shearU':['U']}
    for name,fields in pps.items():
        for f in fields: put(case/'postProcessing'/name/'0'/f,'# test\n0 1\n40 2\n79.98 3\n')
    trace_endpoints(case)
    put(case/'postProcessing/inletP/0/p','39 1\n38 1\n')
    rejects(lambda: trace_endpoints(case))
    print('traces: six channels, full interval and nonmonotone rejection OK')

    d=Driver.__new__(Driver)
    d.root=w/'shared/W2-40'; d.root.mkdir(parents=True)
    put(d.root.parent/'batch.lock')
    d.cfg=dict(cap=4000000,batch_cap=4000000,group_floor=0)
    d._free=lambda *unused: None  # no call to actual CRC storage
    src=w/'sample'; put(src)
    assert d.publish(src,'checkpoint40.tar')==digest(src)
    rejects(lambda: d.publish(src,'checkpoint40.tar'))
    put(d.root.parent/'other_root'/'staging','x'*3000000)
    rejects(lambda: d.publish(src,'blocked.tar'))
    assert not (d.root/'blocked.tar.partial').exists()
    print('publishing: verified digest, repeat refusal, aggregate cap tested before opening .partial OK')
