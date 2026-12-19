import sys,runpy
from pathlib import Path
sys.path.append('/software/p/python/3.12.15/gcc/11.5.0/lib/python3.12/site-packages')
import scipy.signal
print('scipy',scipy.__version__,flush=True)
runpy.run_path(str(Path(__file__).with_name('grant.py')),run_name='__main__')
