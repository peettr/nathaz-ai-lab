"""Static contract checks; no dependency imports, input opens, or model fits."""
import ast
from pathlib import Path
import unittest


class Contract(unittest.TestCase):
    def test_v7_interfaces(self):
        path = Path(__file__).with_name('full_v7.py')
        self.assertTrue(path.is_file(), 'v7 driver not yet implemented')
        tree = ast.parse(path.read_text())
        names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue({'kernel_shap', 'summarize_background', 'fit_counted', 'read_cp_member', 'first_fold_write_probe'} <= names)
        imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertNotIn('interpret.glassbox', imports)
        self.assertIn('sklearn.neural_network', imports)


if __name__ == '__main__':
    unittest.main()
