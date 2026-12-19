from pathlib import Path as P
import zipfile,tarfile,hashlib,csv,io,json
B=P('06_Logs/voxfix_rerun_20261130_0837/batch23_f73ef7e0')
C=P('../38_Collaborative_Research_Lab/06_Work/C38.2')
R=P(__file__).resolve().parent if '__file__' in globals() else P('06_Logs/c38_repeatability_20261213')
D=dict(zip(['caseA_dx2','caseD','bg1H','bg3H'],zip(['v6/A/batchA_attempt_01_G4','v4/batchD_attempt_08','v2/batch2_attempt_05','condor/retry_9ede6bbb/attempt_812746_0'],['A_dx2','D','BG_1H','BG_3H'],['run_lbm_v3v5/lbm_caseA_dx2_v3.csv','run_caseD/lbm_v4/lbm_caseD_v4.csv','run_lbm_v3v5/lbm_bg1H_v5.csv','run_lbm_v3v5/lbm_bg3H_v5.csv'])))
import math
def convert(k,path,baseline=True):
 d,n,c=D[k];ref=(C/c).read_bytes();a=list(csv.reader(ref.decode().splitlines()));assert a[0]==list('id x y z u v w flag'.split())
 z=zipfile.ZipFile(path);assert z.testzip() is None
 reg=json.loads(z.read('production_registration.json'));assert reg['status']=='PASS' and reg['selected_offset_xy_m']==[2,2]
 p=list(csv.DictReader(z.read(n+'_pointvalues.csv').decode().splitlines()));assert len(p)==dict(zip(D,[186,99,195,200]))[k]
 rows=[];ids={r[0] for r in a[1:]}
 for j,r in enumerate(p,1):
  if k=='caseD' and r['kind']!='S':continue
  key={'caseA_dx2':'A','caseD':'D','bg1H':'BG1H_','bg3H':'BG3H_'}[k]+(str(j) if k=='caseA_dx2' else r['point_id'])
  if k=='caseD' and key not in ids:continue
  assert r['mixed_solid']==r['clamped']=='False' and float(r['solid_weight'])==0
  x,y=[float(r[i+'_m']) for i in 'xy'];x,y=(x-352,y-352) if k=='caseA_dx2' else (x,y)
  rows.append([key,x,y,float(r['z_agl_m']),*[float(r[i+'_mean_mps']) for i in 'uvw'],0])
 assert len(rows)==len(ids)==len(a)-1 and (k!='caseD' or len(rows)==33)
 for b,h in zip(rows,a[1:]):
  assert all(map(math.isfinite,b[1:])) and b[0]==h[0] and b[1:4]==list(map(float,h[1:4])) and b[-1]==int(h[-1]),(b,h)
 same=all(b[4:7]==list(map(float,h[4:7])) for b,h in zip(rows,a[1:]));assert same==baseline,(k,same)
 f=io.StringIO();csv.writer(f,lineterminator='\r\n').writerows([a[0]]+rows);data=f.getvalue().encode();print(k,len(rows),'offset',reg['selected_offset_xy_m'],'bytes_equal',data==ref,'values_equal',same,'sha256',hashlib.sha256(data).hexdigest());return data
if __name__=='__main__':
 for k,(d,n,c) in D.items():convert(k,next((B/d).glob(n+'*zip')))
