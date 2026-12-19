import unittest
from b0_gate_metrics import score_pair


class TestGate(unittest.TestCase):
    def test_exact_pair(self):
        t = [0, 1, 2]
        self.assertTrue(score_pair(t, t, [0, 1, -1], [0, 1, -1],
                                   [[0, 2, -1]], [[0, 2, -1]])['within_2pct'])

    def test_worst_floor_not_average(self):
        t = [0, 1, 2]
        r = score_pair(t, t, [0, 1, -1], [0, 1, -1],
                       [[0, 2, -1], [0, 100, -50]], [[0, 2, -1], [0, 103, -50]])
        self.assertEqual(r['max_peak_drift_rel_error'], 0.03)
        self.assertFalse(r['within_2pct'])

    def test_misalignment_and_zero_reference(self):
        with self.assertRaises(ValueError):
            score_pair([0, 1], [0, 2], [0, 1], [0, 1], [[0, 1]], [[0, 1]])
        r = score_pair([0, 1], [0, 1], [0, 1], [0, 1], [[0, 0]], [[0, 0]])
        self.assertIsNone(r['max_peak_drift_rel_error'])
        self.assertIsNone(r['within_2pct'])

    def test_normalization_uses_rms_and_inclusive_limit(self):
        t = [0, 1, 2]
        r = score_pair(t, t, [0, 1, 0], [0, 1, .02], [[0, 100, 0]], [[0, -102, 0]])
        self.assertEqual(r['tip_nrmse'], .02)
        self.assertTrue(r['within_2pct'])


if __name__ == '__main__':
    unittest.main()
