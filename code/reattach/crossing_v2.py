#!/usr/bin/env python3
"""v2 再附点判读（11-29 写，替代 v1 gateB_two.py 的 crossing 用于 v2 判读）。
定义：从 x0 起，第一段「反向」区之后，τx 转为正向并**持续正向至少 lmin 长度**的第一个过零点（线性插值）。
lmin 是本线设的假设值（建议：建筑取 0.05H，后台阶取 0.1h），用来滤掉回流区里的短段噪声正向；结论里报 lmin 的敏感性（×0.5、×2）。
返回 (状态, x)：状态 reattach / reattach_near_end（正向持续到采样线末端但不足 lmin，单报，不当作已再附）/ no_reverse / no_reattach / no_data。"""
import numpy as np
def crossing_v2(x, tx, s0, x0, lmin):
    m = x >= x0; x = np.asarray(x)[m]; tx = np.asarray(tx)[m]; fwd = np.sign(tx) == s0
    if len(x) == 0: return 'no_data', None
    if fwd.all(): return 'no_reverse', None
    i0 = int(np.argmax(~fwd))
    for i in range(i0 + 1, len(x)):
        if fwd[i] and not fwd[i - 1]:
            xc = float(x[i - 1] + (x[i] - x[i - 1]) * (0 - tx[i - 1]) / (tx[i] - tx[i - 1]))
            j = i
            while j < len(x) and fwd[j]: j += 1
            if j == len(x):                                   # 正向一直持续到采样线末端
                return ('reattach', xc) if x[-1] - xc >= lmin else ('reattach_near_end', xc)
            if x[j - 1] - xc >= lmin: return 'reattach', xc
    return 'no_reattach', None
