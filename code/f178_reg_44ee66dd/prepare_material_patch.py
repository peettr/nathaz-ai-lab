"""Print a reviewable diff for an isolated OpenSees source build, never edit in place."""
import difflib
import re
import sys
from pathlib import Path


def patch(text):
    # Positive minVel (including the production default) stays unchanged.
    # Negative minVel opts in to exact piecewise force and consistent tangent.
    text, n = re.subn(r'^\s*minVel = fabs\(minVel\);\n', '\n', text, count=1, flags=re.M)
    assert n == 1
    for function, block in (
        ('getStress', 'const double v0 = -minVel;\n    if (fabs(trialRate) < v0)\n      return C*pow(v0, Alpha-1.0)*trialRate;\n    return copysign(C*pow(fabs(trialRate), Alpha), trialRate);'),
        ('getDampTangent', 'const double v0 = -minVel;\n    if (fabs(trialRate) < v0)\n      return C*pow(v0, Alpha-1.0);\n    return Alpha*C*pow(fabs(trialRate), Alpha-1.0);'),
    ):
        token = [已隐去]'ViscousMaterial::{function}(void)\n{{'
        assert text.count(token) == 1
        text = text.replace(token, token + '\n  if (minVel < 0.0) {\n    ' + block + '\n  }', 1)
    return text


if __name__ == '__main__':
    path = Path(sys.argv[1])
    source = path.read_text()
    updated = patch(source)
    fn = 'SRC/material/uniaxial/ViscousMaterial.cpp'
    sys.stdout.writelines(difflib.unified_diff(source.splitlines(keepends=True), updated.splitlines(keepends=True), 'a/'+fn, 'b/'+fn))
