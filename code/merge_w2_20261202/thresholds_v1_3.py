"""R50.1 v1.3 门槛：7 个比较 × 5 项 = 35 个双侧检验，两次读数 Bonferroni 分配 α1=0.01、α2=0.04（族 0.05）。"""
import json
from scipy.stats import t
m = 7*5
out = {}
for name, a, k in [("look1_T60_k12", 0.01, 12), ("look2_T150_k30", 0.04, 30)]:
    nu = 2*(k-1)  # 等方差参考自由度
    out[name] = dict(alpha=a, m=m, blocks_per_run=k, nu_ref=nu, c=round(float(t.ppf(1-a/(2*m), nu)), 4))
json.dump(out, open("thresholds_v1_3.json", "w"), indent=1, ensure_ascii=False); print(out)
