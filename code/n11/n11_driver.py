#!/usr/bin/env python3
"""R50.2 S0-b N11：DAFoam 驱动（mphys 形式，照 v1 driver_two.py 与 DAFoam tests/runRegTests_DASimpleFoamRegPar.py）。
在 case 目录里运行；读 n11_cfg.json：
  beta: "none" | "field"（betaFINuTilda 作设计变量，值取 n11_g.npy 或 1）| "reg"（DARegression polyTanh，θ 取 cfg.theta）
  mode: "primal"（只跑原问题）| "adfd"（原问题 + 伴随总导数 + OpenMDAO 有限差分 check_totals）
  fd_steps: [h1, h2, h3]（adfd 用），adfd_wrt: "beta" | "reg"
输出：n11_out.json（J、导数、FD 结果、残差末值）。"""
import json, os, sys, math, re, time
from pathlib import Path
import numpy as np
from mpi4py import MPI
import openmdao.api as om
from mphys.core import Multipoint
from mphys.scenarios import ScenarioAerodynamic
from dafoam.mphys import DAFoamBuilder

comm = MPI.COMM_WORLD
def abort(kind, value, tb):
    sys.__excepthook__(kind, value, tb); comm.Abort(89)
sys.excepthook = abort

case = Path.cwd(); cfg = json.loads((case / 'n11_cfg.json').read_text()); info = json.loads((case / 'n11_case.json').read_text())
beta_mode = cfg.get('beta', 'none'); mode = cfg.get('mode', 'primal')
g0 = np.load(case / 'n11_g.npy'); n = len(g0)
opts = {
    'solverName': 'DASimpleFoam', 'printInterval': 1,
    'primalMinResTol': float(cfg.get('primalMinResTol', 1e-12)), 'primalMinResTolDiff': 1e20,
    'primalBC': {'useWallFunction': False},
    'function': {'J': {'type': 'variableVolSum', 'source': 'allCells', 'varName': cfg.get('Jvar', 'nuTilda'),
                       'varType': 'scalar', 'index': 0, 'scale': float(cfg.get('Jscale', 1.0e4))}},
    'normalizeStates': {'U': 1.0, 'p': 0.5, 'nut': 1e-3, 'phi': 1.0, 'nuTilda': 1e-3},
    'adjEqnOption': {'gmresRelTol': 1.0e-12, 'gmresAbsTol': 1.0e-16, 'pcFillLevel': 1, 'jacMatReOrdering': 'rcm', 'gmresMaxIters': 3000, 'gmresRestart': 3000},
    'inputInfo': {},
}
if cfg.get('checkMeshThreshold'):
    opts['checkMeshThreshold'] = cfg['checkMeshThreshold']   # T2: 2D slab grids have huge aspect ratio; TMR grid has a few faces >70 deg
if mode == 'adfd':
    opts['useAD'] = {'mode': 'reverse', 'seedIndex': 0, 'dvName': 'beta' if cfg.get('adfd_wrt', 'beta') == 'beta' else 'reg_model'}
if beta_mode == 'field':
    opts['inputInfo']['beta'] = {'type': 'field', 'fieldName': 'betaFINuTilda', 'fieldType': 'scalar', 'distributed': False, 'components': ['solver', 'function']}
if beta_mode == 'reg':
    opts['regressionModel'] = {'active': True, 'reg_model': {
        'modelType': 'polyTanh', 'inputNames': ['VoS', 'PoD', 'tanhRSA'], 'outputName': 'betaFINuTilda',
        'inputShift': [-0.5, -0.5, 0.0], 'inputScale': [-2.0, 2.0, 1.0], 'outputShift': 0.0, 'outputScale': 1.0,
        'printInputInfo': False, 'writeFeatures': True, 'outputUpperBound': 1.0, 'outputLowerBound': -1.0, 'defaultOutputValue': 0.0}}
    opts['inputInfo']['reg_model'] = {'type': 'regressionPar', 'components': ['solver', 'function']}

class Top(Multipoint):
    def setup(self):
        b = DAFoamBuilder(options=opts, mesh_options=None, scenario='aerodynamic'); b.initialize(self.comm)
        self.add_subsystem('dvs', om.IndepVarComp(), promotes=['*'])
        self.mphys_add_scenario('scenario1', ScenarioAerodynamic(aero_builder=b))
    def configure(self):
        self.dvs.add_output('n11_dummy', val=0.0)
        if beta_mode == 'field':
            v = g0 if cfg.get('beta_from_g', True) else np.ones(n)
            self.dvs.add_output('beta', val=v, distributed=False); self.connect('beta', 'scenario1.beta')
            self.add_design_var('beta', lower=-10., upper=10.)
        if beta_mode == 'reg':
            nP = self.scenario1.coupling.solver.DASolver.getNRegressionParameters('reg_model')
            assert nP == 10, nP
            th = np.array(cfg['theta'], dtype=float); assert th.size == nP
            self.dvs.add_output('reg_model', val=th); self.connect('reg_model', 'scenario1.reg_model')
            self.add_design_var('reg_model', lower=-100., upper=100.)
        self.add_objective('scenario1.aero_post.J')

prob = om.Problem(model=Top()); prob.setup(mode='rev')
t0 = time.time(); prob.run_model(); t1 = time.time()
J = float(prob.get_val('scenario1.aero_post.J')[0])
out = {'J': J, 'primal_s': t1 - t0, 'cfg': cfg}
if mode == 'adfd':
    wrt = 'beta' if cfg.get('adfd_wrt', 'beta') == 'beta' else 'reg_model'
    tot = prob.compute_totals(of=['scenario1.aero_post.J'], wrt=[wrt])
    dJ = np.asarray(tot[('scenario1.aero_post.J', wrt)]).ravel()
    out['dJ_ad'] = dJ.tolist() if dJ.size <= 20 else None
    # direction derivative along v: AD = dJ·v ; FD = central difference with the same v, three step sizes
    if wrt == 'beta':
        rng = np.random.default_rng(20261129); v = rng.standard_normal(n); v /= np.linalg.norm(v)
        x0 = np.array(prob.get_val('beta'))
    else:
        k = int(cfg.get('reg_index', 0)); v = np.zeros(10); v[k] = 1.0; x0 = np.array(prob.get_val('reg_model'))
    out['ad_dir'] = float(dJ @ v); out['fd'] = []
    solver = prob.model.scenario1.coupling.solver
    for h in cfg.get('fd_steps', [1e-3, 1e-4, 1e-5]):
        Js = []
        for s in (+1, -1):
            prob.set_val(wrt, x0 + s * h * v); prob.run_model(); Js.append(float(prob.get_val('scenario1.aero_post.J')[0]))
        out['fd'].append({'h': h, 'Jp': Js[0], 'Jm': Js[1], 'fd': (Js[0] - Js[1]) / (2 * h)})
    prob.set_val(wrt, x0)
if comm.rank == 0:
    (case / 'n11_out.json').write_text(json.dumps(out, indent=1))
    print('N11_DRIVER_DONE', json.dumps({k: out[k] for k in out if k != 'cfg'}))
