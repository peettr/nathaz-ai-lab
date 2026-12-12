"""Analytical PSD gate; no synthetic samples or structural solves."""
import csv
import sys
from scipy.stats import chi2

edges = [12, 24, 48, 96, 192, 384, 768, 1200]  # bin indices at df=1/600 Hz
k_bands = len(edges) - 1
q = 0.001/(2*k_bands)
w = csv.writer(sys.stdout, lineterminator='\n')
w.writerow(['lo_hz','hi_hz','upper_included','lines_per_sample','samples','dof','lower','upper'])
for i,(a,b) in enumerate(zip(edges,edges[1:])):
    last = i == k_bands-1
    k = b-a+int(last)
    nu = 2*k*9
    w.writerow([a/600,b/600,int(last),k,9,nu,format(chi2.ppf(q,nu)/nu,'.16g'),format(chi2.isf(q,nu)/nu,'.16g')])
