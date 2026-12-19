#!/usr/bin/env python3
"""Derive versioned Python sources from the verified v1 files. Never overwrite."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
OLD = HERE.parent
SPECS = {
    'generate_mms.py': ('ae0e6f84945b6bb51b590fbf83f7e48687fc09cd9641c80f30308df75fe269f5', [
        ("sp.Rational('0.11')*T", "sp.Rational('0.80')*T"),
        ('.016*T*E,2+5*z+.65*T*E', '.016*T*E+.10*z*z,2+5*z+.65*T*E+10*z*z'),
    ]),
    'grade_T11.py': ('7f51bb0aea26450e73d51a01c1383ff3cc2aeae29e1cda514d6dc35afcad4b8e', [
        ('    # Exact-limit Richardson model e(h)=C h**p. Report fit and adjacent estimates.\n'
         '    p=float(np.polyfit(np.log(1/np.asarray(LEVELS)),np.log(a),1)[0]) if np.all(a>0) else None\n', ''),
        ('    ef=a[-1]\n', '    # Worst adjacent rate on the finest three levels.\n'
         '    p=min(pairs[1:]) if all(v is not None for v in pairs[1:]) else None\n    ef=a[-1]\n'),
        ('float(np.log2(x/y))', 'math.log2(float(x))-math.log2(float(y))'),
    ]),
    'build_cases.py': ('d90f72d5f46100ec9e86e74f35fcd83bcc63fa466361455041f293fa27793288', []),
}


def main():
    prepared = {}
    for filename, (digest, changes) in SPECS.items():
        src = (OLD / filename).read_bytes()
        if hashlib.sha256(src).hexdigest() != digest:
            raise ValueError(f'baseline hash mismatch: {filename}')
        dst = HERE / filename
        if dst.exists():
            raise FileExistsError(dst)
        text = src.decode()
        for anchor, new in changes:
            if text.count(anchor) != 1:
                raise ValueError(f'non-unique anchor: {anchor!r}')
            text = text.replace(anchor, new, 1)
        compile(text, str(dst), 'exec')
        prepared[dst] = text
    for dst, text in prepared.items():
        with dst.open('x', encoding='utf-8') as f:
            f.write(text)


if __name__ == '__main__':
    main()
