#!/usr/bin/env python3
"""Generate the L-b0 analytic coefficient module in CRC private staging only."""
import argparse
import hashlib
from pathlib import Path

ROOT = Path('/groups/kareem/[用户]/L22_6/L22_6_T11_private')
BASE = ROOT / 'v2/diagnostic_20261130_02/generate_mms.py'
EXPECTED = '36f14db61c45be640a1df3fefb428b0f93104e1911b47fc8d33694bb5cba1f86'


def build(data):
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        raise ValueError('wrong baseline hash')
    text = data.decode()
    anchor = "if __name__=='__main__':"
    if text.count(anchor) != 1:
        raise ValueError('missing or repeated insertion anchor')
    extra = '''def evaluate_lb0(x,z):
    # Prescribed, no viscosity/production limiter and no cross-diffusion RHS.
    # Preserve full analytic F1 expression, including CD in its blending argument.
    u,w,k,o=primitive()(x,z)
    U,W,K,O=(J(*f[:3]) for f in (u,w,k,o))
    ux,wx,kx,ox=(J(f[1],f[3],f[4]) for f in (u,w,k,o))
    uz,wz,kz,oz=(J(f[2],f[4],f[5]) for f in (u,w,k,o))
    d=J(np.maximum(z,1e-12),0.,np.asarray(z)>0)
    cd=2*.856*(kx*ox+kz*oz)/O
    a=K**.5/(.09*O*d); b=500*NU/(d*d*O)
    f1=((a.mx(b)).mn(4*.856*K/(cd.mx(1e-10)*d*d)).mn(10.)**4).tanh()
    nut=K/O
    Dk=NU+nut*(1.0+(.85-1.0)*f1)
    Do=NU+nut*(.856+(.5-.856)*f1)
    gamma=.44+(5/9-.44)*f1
    beta=.0828+(.075-.0828)*f1
    s2=2*ux**2+2*wz**2+(uz+wx)**2
    adv=lambda f: U.v*f[1]+W.v*f[2]
    diff=lambda D,f: D.v*(f[3]+f[5])+D.x*f[1]+D.z*f[2]
    Pk=(nut*s2).v; Po=(gamma*s2).v
    sink_k=.09*O.v; sink_o=(beta*O).v
    Sk=adv(k)-diff(Dk,k)-Pk+sink_k*K.v
    So=adv(o)-diff(Do,o)-Po+sink_o*O.v
    return dict(k=K.v, omega=O.v, F1=f1.v, Dk=Dk.v, Do=Do.v,
                Pk=Pk, Po=Po, sink_k=sink_k, sink_o=sink_o, Sk=Sk, So=So)


def lb0_flux(x0,z0,x1,z1):
    # Segment oriented in the x-z plane; outward normal is (dz,-dx).
    # With U=psi_z, W=-psi_x, integrate the normal component exactly.
    x,z=sp.symbols('x z')
    psi=sp.lambdify((x,z),psi_expr(x,z),'numpy')
    return .01*(psi(x1,z1)-psi(x0,z0))

'''
    out = text.replace(anchor, extra + anchor)
    compile(out, 'generate_lb0_mms.py', 'exec')
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, help='optional fresh file under CRC private layered root')
    a = p.parse_args()
    out = build(BASE.read_bytes())
    print('lb0 analytic module SHA256', hashlib.sha256(out.encode()).hexdigest())
    if a.out:
        if not a.out.resolve().is_relative_to((ROOT / 'layered').resolve()):
            p.error('--out must be under CRC private layered root')
        with a.out.open('x') as f:
            f.write(out)


if __name__ == '__main__':
    main()
