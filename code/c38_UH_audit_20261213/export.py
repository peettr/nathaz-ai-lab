from audit import *
assert all(r[-1] for r in checks) and len(rows)==7 and len(points)==33 and len(R)==20
assert get(A/'profile_caseA.dat')==get(F/'A_dx2/wind_bc/profile.dat')
def save(n,header,rr):
 with (o/n).open('x',newline='') as f:
  w=csv.writer(f);w.writerow(header);w.writerows(rr)
for i,r in enumerate(rows):
 k,H,raw,q,hi,val,w,err,obs,*_=r
 r.extend([['v3','v4','v5','v5','v1','v1','v1'][i], 'no archived upstream U(H)', ['none; tunnel Inflow','none; AF_caseD','U/UH times 3.1','U/UH times 3.1','none; AF_caseC','none; AF_caseC','none; AF_caseC'][i],100*(raw/w-1),['6.751 @ 240,384','10.071 @ 480','5.381662 @ 205','5.381662 @ 205','6.201 @ 120,150','6.201 @ 120,150','6.201 @ 120,150'][i],next((p['archive'] for p in points if p['case']==k),''),str(F/k)])
 print(k,r[18][:12],r[19][:12],r[20][:12],r[24])
save('UH.csv','case H_m profile_H profile_Hplus1 profile_Hplus2 deck_effective_H tunnel grid_difference_pct old_only_x2_tuple_y_speed_u first_sample last_sample window_end stride N release_GPU old_probe_GPU release_zip zip_sha256 conf_sha256 profile_sha256 old_profiles_upstream_sha256 release release_measurement scaling nominal_difference_pct SI_Reference_U_at_file_z old_archive deck_directory'.split(),rows)
save('upstream.csv',points[0].keys(),[p.values() for p in points]);save('bytecheck.csv',['case','source','source_sha256','release_sha256','identical'],checks)
for path in inv:
 z=zipfile.ZipFile(path)
 for n in z.namelist():
  if n.endswith(('.log','.csv','.json')): files[str(P(path).absolute())+'!'+n]=sha(z.read(n))
for p in oz:
 z=zipfile.ZipFile(p)
 for n in ['solver.log','vtk_header_sha256.json']:files[str(p.absolute())+'!'+n]=sha(z.read(n))
save('sources.csv',['path_or_archive!member','sha256'],sorted(files.items()));save('zip_inventory.csv',['archive','member'],[(p,n) for p in inv for n in inv[p]])
