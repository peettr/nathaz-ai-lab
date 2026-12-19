"""L26.3 tpl6 add-on cell N = 22: the 22 real TPU geometries (H1 training 17 + the 5 x_h = 5 cases) ALL used for training.
Wraps tpl5_enum.py unchanged; only the split is replaced (all rows -> training, empty test, so rmse_test is NaN).
Usage: python tpl6b_enum.py <data_dir> <out_json> [n_struct for smoke test only]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tpl3_run as T, tpl5_enum as E
from common import load


def data_all(dd, ds, scheme):
    d = load(os.path.join(dd, 'tpu_stats.csv')); return d, d.iloc[:0]


T.data = data_all
if __name__ == '__main__':
    E.main(sys.argv[1], 'mean_f3', 'ALL22', sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'all', '8', '5')   # optional n_struct only for a smoke test
