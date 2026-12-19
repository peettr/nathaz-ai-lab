import importlib, sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
r=importlib.import_module(sys.argv.pop(1))

class Rulings(unittest.TestCase):
    def test_clipped_weight(self):
        a=np.array([[0,2],[1,6],[4,10]],float)
        w,v=r.weighted_rows(a,.5,5)
        np.testing.assert_allclose(w,[.5,3,1]); np.testing.assert_allclose(v[:,0],[2,6,10])
        self.assertAlmostEqual(r.moments(v,w)[0][0],29/4.5)
    def test_rho_undefined_and_grid(self):
        x=np.arange(0,240.001,.04); a={'force':np.column_stack((x,np.sin(x)))}
        b={'force':np.column_stack((x,np.ones(len(x))))}
        self.assertTrue(r.independence([a,b],0,30,.125)['fallback_r1'])
        d=r.independence([a,a],0,30,.125)
        self.assertEqual(d['grid_dt'],.01); self.assertAlmostEqual(d['rho_max'],1)
    def test_st_start_binning(self):
        a=np.array([[1,7],[8,8],[16,8]],float)
        np.testing.assert_array_equal(r.periods_in(a,0,8),[7])
        np.testing.assert_array_equal(r.periods_in(a,8,9),[8])
        self.assertEqual(len(r.periods_in(a,9,15)),0)
        t=np.arange(0,80.01,.04)
        p=r.intervals(np.column_stack((t,np.sin(2*np.pi*t/8)+.3*np.sin(2*np.pi*t*.7))),0,80)
        self.assertAlmostEqual(p[:,1].mean(),8,places=2)
    def test_st_missing_and_zero(self):
        self.assertIsNone(r.block_sd([None,1]))
        self.assertEqual(r.block_sd([None,1,1]),0)
        self.assertIsNone(r.slope([2,0,1]))
        self.assertGreater(r.slope([1,2,4]),0)
    def test_tau_without_equivalence(self):
        for d,a,b,expected in [(1,1,1,'1b'),(1,-1,1,'4'),(.01,.01,.01,'5')]:
            self.assertEqual(r.verdict('tau_SL',d,.01,4,a,b,None,False),expected)
            print('TAU_NO_E',d,a,b,expected)

if __name__=='__main__': unittest.main(verbosity=2)
