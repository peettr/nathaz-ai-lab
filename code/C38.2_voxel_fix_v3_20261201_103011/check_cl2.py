"""Validate unmodified compiler input under CL2.0, plus the historical CL1.2 test-only compatibility form."""
from pathlib import Path
import hashlib, os, re, subprocess
D=Path(__file__).resolve().parent
O=D/'compile_checked'
P=D/'opencl_final'; P.mkdir()
C=D.parent/'R21.4a_T15_second_layer_WM/continuation8b_20261119_0026/local_clang'
clang=C/'usr/bin/clang-14'
env={**os.environ,'LD_LIBRARY_PATH':f'{C}/usr/lib/llvm-14/lib:{C}/usr/lib/x86_64-linux-gnu'}
files={v:sorted(O.glob(f'*_{v}.cl')) for v in ('raw','plain','sponge')}
all_ok=True
for k,ff in files.items():
    assert len(ff)==8, (k,len(ff))
    sha={hashlib.sha256(x.read_bytes()).hexdigest() for x in ff}
    assert len(sha)==1
    print(k,'all 8 byte-identical',sha.pop(),flush=True)
    if k=='raw':continue
    for p in ff:
        text=p.read_text()
        # Three pre-existing file-scope constants are legal in CL2.0. The line's
        # CL1.2 compatibility fixture explicitly supplies their address space.
        compat,n=re.subn(r'(?m)^const\nfloat\n(def_domain_offset_[xyz])\n',r'constant\nfloat\n\1\n',text)
        assert n==3
        cp=P/f'{p.stem}_cl12_compat.cl';cp.write_text(compat)
        for std,f in [('CL2.0',p),('CL1.2',cp)]:
            cmd=[str(clang),'-x','cl',f'-cl-std={std}','-fsyntax-only','-cl-finite-math-only','-cl-no-signed-zeros','-cl-mad-enable',str(f)]
            res=subprocess.run(cmd,capture_output=True,env=env)
            (P/f'{p.stem}_{std}.log').write_bytes((' '.join(cmd)+f'\nexit={res.returncode}\n').encode()+res.stdout+res.stderr)
            print(p.name,std,'exit',res.returncode,flush=True);all_ok &= res.returncode==0
raise SystemExit(0 if all_ok else 1)
