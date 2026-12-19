"""Offline preparation: replace only the frozen-state omega audit evaluator."""
import argparse
import hashlib
from pathlib import Path

EXPECTED = 'a8374dcb1709fcb99a21f79a0cb51a2786565ed1c283364108b537c6a8275ac5'
START = '        // Record the signed balance in each cell before relaxation: residual = b - A*x.\n'
STOP = '        omegaEqn.ref().relax();'
REPLACEMENT = '''        // Audit at the stored field before relaxation, in residual (RHS-LHS) units.
        const auto tAdv = fvc::div(alphaRhoPhi, omega_);
        const auto tDiff = fvc::laplacian(alpha*rho*DomegaEff(F1), omega_);
        const auto tSource = fvModels.source(alpha, rho, omega_);
        const auto& so = tSource().source();
        const auto& ar = tAdv().primitiveField();
        const auto& di = tDiff().primitiveField();
        const scalarField total(omegaEqn().residual());
        Info().precision(17);
        forAll(total,i)
        {
            const scalar aw=alpha()[i]*rho()[i];
            const scalar w=omega_[i];
            const scalar prod=aw*gamma[i]*min(GbyNu[i],(c1_.value()/a1_.value())*betaStar_.value()*w*max(a1_.value()*w, b1_.value()*F23[i]*Foam::sqrt(S2[i])));
            const scalar react=-aw*beta[i]*w*w;
            // SuSp evaluates to coefficient*field at the same frozen field,
            // independently of whether its positive or negative branch is implicit.
            const scalar cd=aw*(scalar(1)-F1[i])*CDkOmega()[i];
            const scalar dilat=-(2.0/3.0)*aw*gamma[i]*divU[i]*w;
            const scalar vol=this->mesh_.V()[i];
            const scalar src=-so[i]/vol;
            const scalar tally=-ar[i]+di[i]+src+react+cd+dilat+prod;
            if (!std::isfinite(tally) || !std::isfinite(total[i])) FatalErrorInFunction << "non-finite omega audit" << abort(FatalError);
            Info<< "T11_TERMS " << i << ' ' << w << ' ' << -ar[i] << ' ' << di[i] << ' ' << src << ' ' << react << ' ' << cd << ' ' << dilat << ' ' << prod << ' ' << total[i]/vol << ' ' << total[i]/vol-tally << nl;
        }
'''


def patch(raw):
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError('wrong base source hash')
    s = raw.decode()
    include = '#include "wallDist.H"\n'
    if s.count(include) != 1 or s.count(START) != 1:
        raise ValueError('nonunique source anchors')
    start = s.index(START)
    stop = s.index(STOP, start)
    s = s[:start] + REPLACEMENT + s[stop:]
    return s.replace(include, include + '#include "fvcDiv.H"\n#include "fvcLaplacian.H"\n', 1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('base', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = patch(args.base.read_bytes())
    with args.output.open('x') as target:
        target.write(result)
