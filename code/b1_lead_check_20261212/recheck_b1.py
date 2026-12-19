# Lead independent recheck of batch-1 cells; does not import the frozen judge. Geodesic replaced by same-radius haversine.
import csv,json,os,hashlib
from datetime import datetime as D
from math import radians as R,sin,cos,asin,sqrt,inf
J='./23_AI_Weather/06_Logs/k_gc37x_judge/'
cfg=json.load(open(J+'b1_full_v1/config_b1_full_v1.json'))['events']
res=json.load(open(J+'b1_full_v1/RESULT_b1_full_v1.json'))['events']
def dist(a,b,c,d):
    return 2*6371.229*asin(sqrt(sin(R(c-a)/2)**2+cos(R(a))*cos(R(c))*sin(R(d-b)/2)**2))
rd=lambda p:list(csv.DictReader(open(p)))
T=D.fromisoformat
def onset(obj,tier,w):   # recomputed from objects, not read from onset.csv
    t=sorted({T(r['time_utc']) for r in obj if int(r['tier'])==tier and float(r['nearest_cell_km'])<=50 and w[0]<=T(r['time_utc'])<=w[1]})
    if not t: return None,'R'
    return t[0],('L' if t[0]==w[0] else '')
def near(obj,ft,tier,anc,st):
    f=min(ft,key=lambda t:(abs((T(t)-anc).total_seconds()),t))
    c=[r for r in obj if int(r['tier'])==tier and T(r['time_utc'])==T(f)]
    return min(c,key=lambda r:dist(*st,float(r['lat']),float(r['lon']))) if c else None
out=[];bad=0
for e in ('N1','N3','N4'):
    c=cfg[e];ev=c['event_times'];st=c['station'];anc=T(ev['anchor']);ow=[T(x) for x in ev['onset_win']];xw=[T(x) for x in ev['exist_win']]
    O=rd(f"{c['obs_dir']}/{e}_OBS_objects.csv");Of=json.load(open(f"{c['frame_times_dir']}/{e}_frame_times.json"));Of=Of['OBS'] if isinstance(Of,dict) else Of
    for L in ('24h','48h','72h'):
        d,ai,gf,dt=c['leads'][L]['pairs'][0];v={}
        for tier in (64,16):
            ob=near(O,Of,tier,anc,st);to,co=onset(O,tier,ow);row=dict(event=e,lead=L,tier=tier,obs_onset=str(to),obs_cens=co)
            for a,m in (('AI',ai),('GFS',gf)):
                X=rd(f'{d}/{m}_objects.csv');F=json.load(open(f'{d}/{m}_frame_times.json'));F=F[a] if isinstance(F,dict) else F
                n=near(X,F,tier,anc,st);t,cn=onset(X,tier,ow)
                row[a+'_pos_km']=dist(float(ob['lat']),float(ob['lon']),float(n['lat']),float(n['lon'])) if n and ob else None
                row[a+'_dt_min']=(t-to).total_seconds()/60 if t else None; row[a+'_cens']=cn
                row[a+'_exist']=any(int(r['tier'])==tier and float(r['nearest_cell_km'])<=150 and xw[0]<=T(r['time_utc'])<=xw[1] for r in X)
                o=[r for r in rd(f'{d}/{m}_onset.csv') if int(r['tier'])==tier][0]
                if (T(o['first_utc']) if o['first_utc'] else None)!=t and not cn: print('ONSET DIFF',m,tier,o['first_utc'],t);bad+=1
            frozen=res[e]['cells'][L]['formal'][str(tier)]
            row['frozen_position'],row['frozen_time'],row['frozen']=frozen['position'],frozen['time'],frozen['verdict']
            P=row['AI_pos_km']<=row['GFS_pos_km']+50 if None not in(row['AI_pos_km'],row['GFS_pos_km']) else None
            E=not(row['GFS_exist'] and not row['AI_exist'])
            end=(ow[1]-to).total_seconds()/60
            def b(a):
                if row[a+'_cens']=='R': return end,inf
                if row[a+'_cens']=='L': return abs(row[a+'_dt_min']),inf
                return (abs(row[a+'_dt_min']),)*2
            (al,au),(gl,gu)=b('AI'),b('GFS'); Z=True if au<=gl+60 else False if al>gu+60 or (al==gu+60 and row['AI_cens']=='R') else None
            row['mine']='非不差于' if False in(P,E,Z) else '不差于' if P and E and Z else '不判'; row['mine_P'],row['mine_T']=P,Z
            for k in('AI','GFS'):
                if row[k+'_pos_km'] is not None and abs(row[k+'_pos_km']-frozen['position_distance_km'][k])>1e-6: print('POS DIFF',e,L,tier,k);bad+=1
            if row['mine']!=row['frozen']: print('VERDICT DIFF',e,L,tier,row['mine'],row['frozen']);bad+=1
            out.append(row)
with open(J+'b1_lead_check_20261212/recheck_b1.csv','w',newline='') as f:
    w=csv.DictWriter(f,out[0].keys());w.writeheader();w.writerows(out)
for r in out: print(r['event'],r['lead'],r['tier'],'pos %s/%s'%tuple(None if r[k] is None else round(r[k],1) for k in('AI_pos_km','GFS_pos_km')),'dt',r['AI_dt_min'],r['AI_cens'],r['GFS_dt_min'],r['GFS_cens'],'obs',r['obs_onset'],r['obs_cens'],r['AI_exist'],r['GFS_exist'],r['mine_P'],r['mine_T'],r['mine'],r['frozen'])
print('differences',bad)
