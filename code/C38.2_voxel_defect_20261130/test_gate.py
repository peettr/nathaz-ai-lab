import unittest
import numpy as np
from audit_voxels import ray_mask, interior_verdict

class GateTests(unittest.TestCase):
    def test_diagonal_replay(self):
        v=np.array([[[0,0,z],[4,0,z],[0,4,z]] for z in (0,4)]+[[[4,4,z],[0,4,z],[4,0,z]] for z in (0,4)],np.float32)
        m,_=ray_mask(v,(7,7,8),1.)
        self.assertFalse(m[3,3,3]); self.assertTrue(m[3,2,2])
    def test_interior(self):
        self.assertEqual(interior_verdict(99,100),'FAIL')
        self.assertEqual(interior_verdict(999,1000),'PASS')
        self.assertEqual(interior_verdict(0,0),'UNRESOLVED')

if __name__=='__main__': unittest.main()
