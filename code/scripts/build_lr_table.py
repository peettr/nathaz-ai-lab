"""Build the low-rise per-building table (dev group only; sealed H0=12 group filtered before any Cp file is opened)
with lc_common.load_lr, for the ③ power-law template runs on Colab. Usage: python build_lr_table.py lc_args.json out.csv"""
import json, sys
from lc_common import load_lr
a = json.load(open(sys.argv[1])); df = load_lr(a['lr_stats'], a['lr_coords'])
df.to_csv(sys.argv[2], index=False); print(len(df), df.case.nunique())
