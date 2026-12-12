import math
import sys
import unittest

import numpy as np

import envcheck_v4 as e


P = np.array([100000, 90000, 80000, 60000, 40000, 20000, 10000, 7000.])
Z = np.array([0, 1000, 2000, 4000, 6000, 9000, 13000, 16000.])
T = np.array([300, 294, 286, 267, 243, 217, 204, 199.])
LEVELS = [1000,975,950,925,900,850,800,750,700,650,600,550,500,450,400,350,300,250,200,150,100,70,50,30,20,10,7,5,3,2,1]


def col(p=P, z=Z, t=T, q=None, u=None, v=None, ps=100001, zs=-1, u10=0, v10=0, storm=(0, 0)):
    return e.column(p, z, t, np.zeros_like(p) if q is None else q,
                    np.zeros_like(p) if u is None else u,
                    np.zeros_like(p) if v is None else v, ps, zs, u10, v10, storm)


def fields(n=200):
    a = np.arange(n, dtype=float)[None, :]/n
    f = {('SOILHGT', 200100): np.zeros_like(a),
         ('UU', 200100): a.copy(), ('VV', 200100): a.copy()}
    for hpa in LEVELS:
        p = hpa*100
        t, q = 260+a, .001+a*.001
        f['GHT', p] = 287.05*t*(1+.608*q/(1-q))/9.80665*np.log(101000/p)
        f['TT', p] = t.copy()
        f['SPECHUMD', p] = q.copy()
        f['UU', p] = a.copy()
        f['VV', p] = -a.copy()
    return f, np.ones_like(a, dtype=bool)


class Surface(unittest.TestCase):
    def test_log_interp_and_extrap(self):
        p, z = [100000, 81000], [100, 2100]
        self.assertAlmostEqual(e.surface_pressure(p, z, 1100), 90000)
        self.assertAlmostEqual(e.surface_pressure(p, z, -900), 100000/0.9)

    def test_invalid_surface(self):
        for z, zs in [([100, 100], 0), ([100, 2100], 2100), ([100, np.nan], 0)]:
            self.assertTrue(math.isnan(e.surface_pressure([100000, 81000], z, zs)))


class Column(unittest.TestCase):
    def test_dry_limit(self):
        r = col()
        self.assertEqual(r['status'], dict(thermo='ok', wind='ok', cape0=['MLCAPE', 'MUCAPE']))
        self.assertEqual([r['MLCAPE'], r['MUCAPE']], [0, 0])

    def test_moist_positive_cape(self):
        r = col(q=np.array([.021, .015, .011, .006, .003, .001, 0, 0]))
        self.assertEqual(r['status']['thermo'], 'ok')
        self.assertEqual(r['status']['cape0'], [])
        self.assertGreater(r['MLCAPE'], 0)
        self.assertGreater(r['MUCAPE'], 0)

    def test_thermo_ignores_unused(self):
        q = np.zeros_like(P); q[[0, -1]] = np.nan
        self.assertEqual(col(ps=99000, q=q)['status']['thermo'], 'ok')
        q[6] = -0.01
        self.assertEqual(col(ps=99000, q=q)['status']['thermo'], '删失:非有限值')

    def test_priority_and_independent_wind(self):
        r = col(p=P[2:5], z=Z[2:5], t=T[2:5], ps=99000, zs=0)
        self.assertEqual(r['status']['thermo'], '删失:ML层不足')
        self.assertEqual(r['status']['wind'], 'ok')
        self.assertTrue(math.isnan(r['MLCAPE']) and math.isnan(r['MUCAPE']))

    def test_ml_only(self):
        r = col(ps=100000, zs=0)
        self.assertEqual(r['status']['thermo'], '删失:ML层不足')
        self.assertTrue(math.isnan(r['MLCAPE']))
        self.assertEqual(r['MUCAPE'], 0)

    def test_shared_status(self):
        z = Z.copy(); z[-1] = float('nan')
        self.assertEqual(col(z=z)['status']['wind'], '删失:非有限值')
        z = Z.copy(); z[1] = 0
        self.assertEqual(col(z=z)['status']['thermo'], '删失:高度不升高')
        self.assertEqual(col(zs=20000)['status']['wind'], '删失:无地上层')
        with self.assertRaises(ValueError):
            col(ps=30000)
        with self.assertRaises(ValueError):
            col(storm=(0, float('inf')))

    def test_right_motion_and_shear(self):
        r = col(zs=0, u=Z/1000, u10=.01, storm=None)
        self.assertAlmostEqual(r['SHEAR06'], 5.99)
        self.assertAlmostEqual(r['BUNK_U'], (39+.01)/13)
        self.assertAlmostEqual(r['BUNK_V'], -7.5)
        self.assertAlmostEqual(r['SRH01'], 7.5*.99)

    def test_zero_bunkers_shear_does_not_zero_bulk(self):
        z = np.array([0,500,1000,2000,3000,5500,6000,7000.])
        r = col(z=z, u=np.array([50,2,0,0,0,0,2,np.nan]), zs=0, storm=None)
        self.assertEqual(r['SHEAR06'], 2)
        self.assertEqual(r['status']['wind'], '删失:剪切为零')
        self.assertTrue(math.isnan(r['BUNK_U']) and math.isnan(r['SRH01']))

    def test_signed_and_positive_segments(self):
        r = col(zs=0, u=Z/1000, u10=.01, v10=2,
                v=np.array([17,0,0,0,0,0,0,np.nan]), storm=(0, 1))
        self.assertAlmostEqual(r['SRH01'], 1.01)
        self.assertAlmostEqual(r['SRH03'], -.99)
        self.assertAlmostEqual(r['SRH03_pos'], 1.01)
        self.assertEqual([r['BUNK_U'], r['BUNK_V']], [0, 1])


class To31(unittest.TestCase):
    def test_interpolation_and_exact_match(self):
        base = ([100000, 90000, 80000], [100, 1000, 2000], [290, 280, 270],
                [0, .02, .04], [2, 3, 4], [3, 2, 1], 100001, 0)
        p,z,t,q,u,v = e.to31(*base)
        i = list(p).index(95000)
        w = math.log(100000/95000)/math.log(100000/90000)
        self.assertAlmostEqual(z[i], 100+900*w)
        self.assertAlmostEqual(q[i], w*.02/(.98+w*.02))
        self.assertEqual(p[-1], 80000)
        p,*_ = e.to31(*base[:2], [290, np.nan, 270], *base[3:])
        np.testing.assert_array_equal(p, [100000, 80000])


class QC(unittest.TestCase):
    def test_threshold_and_mask(self):
        f,m = fields()
        self.assertEqual(e.field_qc(f,m)[0], [])
        f['UU',200100][0,0] = 151
        messages, bad = e.field_qc(f,m)
        self.assertEqual(messages, [])
        self.assertEqual(bad.sum(), 1)
        f['VV',200100][0,1] = -151
        self.assertEqual([x[0] for x in e.field_qc(f,m)[0]], ['②'])
        m[0,1] = False; f['TT',1000][0,1] = np.nan
        messages, bad = e.field_qc(f,m)
        self.assertEqual([x[0] for x in messages], ['②'])
        self.assertFalse(bad[0,1])

    def test_nonfinite_checked_despite_rule_3(self):
        f,m = fields()
        f['GHT', 100][0,:2] = -1
        f['UU',200100][0,:2] = np.nan
        messages,bad = e.field_qc(f,m)
        self.assertEqual([x[0] for x in messages], ['①','③'])
        self.assertEqual(bad.sum(), 2)

    def test_hydrostatic_fail_independent(self):
        f,m = fields()
        f['GHT', 50000][0,:2] += 200
        messages,bad = e.field_qc(f,m)
        self.assertEqual([x[0] for x in messages], ['④'])
        self.assertEqual(bad.sum(), 2)

    def test_constant_and_inverted_boundary_layer(self):
        f,m = fields(30)
        f['UU', 97500] *= -1
        f['SPECHUMD', 30000][:] = .000001
        self.assertEqual([x[0] for x in e.field_qc(f,m)[0]], ['⑤','⑥'])
        m[0,0] = False
        self.assertEqual(e.field_qc(f,m)[0], [])


if __name__ == '__main__':
    r = unittest.main(verbosity=2, exit=False).result
    bad = len(r.failures) + len(r.errors)
    print(f'SUMMARY total={r.testsRun} passed={r.testsRun-bad-len(r.skipped)} failed={bad} errors={len(r.errors)}')
    sys.exit(not r.wasSuccessful())
