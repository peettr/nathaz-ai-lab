import ast
from pathlib import Path
import unittest

class SolveFailure(RuntimeError):
    pass

class RetryTest(unittest.TestCase):
    def run_trial(self, outcomes):
        events=[]
        ns=dict(SolveFailure=SolveFailure,emit=lambda **e: events.append(e))
        tree=ast.parse(Path(__file__).with_name('production_wave.py').read_text())
        tree.body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='calibration_retry']
        exec(compile(tree,'driver','exec'),ns)
        callbacks=[]
        def solve():
            callbacks.append('solve')
            result=next(outcomes)
            if isinstance(result,Exception): raise result
            return result
        try:
            result=ns['calibration_retry'](solve,lambda: callbacks.append('wipe'), 'F050',1.,.003)
        except (SolveFailure,ValueError) as e: result=e
        return result,callbacks,events

    def test_retry_success(self):
        result, calls, events=self.run_trial(iter([SolveFailure('exhausted'),7]))
        self.assertEqual(result,(7,1))
        self.assertEqual(calls,['solve','wipe','solve'])
        self.assertEqual([e['calibration_retries'] for e in events],[1])

    def test_normal(self):
        self.assertEqual(self.run_trial(iter([7])),((7,0),['solve'],[]))

    def test_double_failure(self):
        result,calls,events=self.run_trial(iter([SolveFailure('first'),SolveFailure('second')]))
        self.assertEqual(str(result),'second')
        self.assertEqual(calls,['solve','wipe','solve'])
        self.assertEqual([e['stage'] for e in events],['calibration_retry','calibration_retry_failed'])

    def test_unrelated_failure(self):
        result,calls,events=self.run_trial(iter([ValueError('input')]))
        self.assertIsInstance(result,ValueError)
        self.assertEqual((calls,events),(['solve'],[]))

if __name__=='__main__': unittest.main()
