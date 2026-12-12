"""Compute node entry: run original screen once; reject any nonfinite field."""
import numpy as np
import screen_cd_v5 as screen

original = screen.fields

def checked(*args):
    result = original(*args)
    for i, value in enumerate(result):
        if not np.isfinite(value).all():
            raise FloatingPointError('nonfinite field %d at %r' % (i,args[-1]))
    return result

if __name__ == '__main__':
    np.seterr(invalid='raise',divide='raise',over='raise')
    screen.fields = checked
    screen.main()
