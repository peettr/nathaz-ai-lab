# Lead 12-16: descriptive paired t intervals from frozen judge output (read-only). d = per-seed paired difference in percentage points.
# L,U = mean(d) -/+ t_{0.975,4} * sd(d, ddof=1) / sqrt(5); t_{0.975,4}=2.7764451052
import csv,statistics as st,json,sys
from pathlib import Path
P=Path(__file__).resolve().parent.parent/'judge_d8'
T=2.7764451052;S=('11','23','37','53','71')
for r in csv.DictReader(open(P/'paired.csv')):
  if r['D8_lead']=='48h' and r['variable'] in('I','speed10'):
    d=[float(r[k]) for k in S];m=st.mean(d);s=st.stdev(d);h=T*s/5**.5;pos=sum(x>0 for x in d)
    print(f"{r['variable']}|A1−{r['A1_minus'].upper()}|{m:+.2f}|{s:.2f}|正{pos}/负{5-pos}|[{m-h:+.2f}, {m+h:+.2f}]")
