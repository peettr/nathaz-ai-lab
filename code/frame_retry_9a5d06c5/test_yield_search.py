import unittest
from yield_search import bisect_yield

class SearchTests(unittest.TestCase):
    def test_shrinks(self):
        rows=[]
        factor, row=bisect_yield(lambda x: {'mu_median':9-2*x}, (0,9),(4,1), rows)
        self.assertEqual([r['factor'] for r in rows],[2,3])
        self.assertEqual((factor,row['mu_median']),(3,3))

    def test_reversal_retained(self):
        rows=[]
        with self.assertRaisesRegex(RuntimeError,'nonmonotonic'):
            bisect_yield(lambda x: {'mu_median':9},(0,8),(4,0),rows)
        self.assertEqual(len(rows),1)

    def test_exhaustion(self):
        rows=[]
        with self.assertRaisesRegex(RuntimeError,'10 trials'):
            bisect_yield(lambda x: {'mu_median':5 if x<1.234 else 1},(0,5),(4,1),rows)
        self.assertEqual(len(rows),10)

    def test_failed_solve_retained(self):
        rows=[]
        def bad(x):
            raise RuntimeError('analyze=-3')
        with self.assertRaisesRegex(RuntimeError,'analyze=-3'):
            bisect_yield(bad,(0,8),(4,0),rows)
        self.assertEqual(rows,[{'factor':2,'error':'analyze=-3'}])
