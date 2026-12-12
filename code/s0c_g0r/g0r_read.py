#!/usr/bin/env python3
"""G0 续算只读核对。残差：日志每步各场第一次 'Solving for' 的初始残差。
单点 U = max_{z<=48}|U-U_in|/U_in，U_in = u*/kappa ln((z+z0)/z0)，同 g0_post_v2.py；前后差 = max_{z<=48}|U_后/U_前-1|。只报数，不判 §3.2。"""
import re,json,tarfile,numpy as np
F=['Ux','Uy','Uz','p','nuTilda'];o={}
def log(t):
    S=[];cur=None
    for l in t.splitlines():
        m=re.match(r'Time = (\d+)',l)
        if m:
            if int(m[1])>0 and (not S or S[-1][0]!=int(m[1])): cur={};S.append((int(m[1]),cur))
            continue
        m=re.search(r'Solving for (\w+), Initial residual = ([\d.eE+-]+), .*No Iterations (\d+)',l)
        if m and cur is not None and m[1] not in cur: cur[m[1]]=float(m[2])
    return S
B='../s0c/'
PRE={'medium_C1':(B+'back_g0/medium_C1',B+'back_g0/medium_C1_profiles_v2.json',1249),'fine_C1':(B+'back_g0/fine_C1',B+'back_g0/fine_C1_profiles_v2.json',2408),
'medium_C2':(B+'back_g0c2/medium_C2',B+'back_g0c2/medium_C2_profiles.json',1707),'fine_C2':(B+'back_g0c2/fine_C2',B+'back_g0c2/fine_C2_profiles.json',3325)}
for n,(d,pj,T) in PRE.items():
    cold=log(open(d+'/log.n11').read()); tf=tarfile.open(f'back_1840612/out/{n}_log.tgz')
    S=log(tf.extractfile('log.n11').read().decode()); m=json.load(tf.extractfile('g0_meta.json'))
    A=np.array([[s[1][f] for f in F] for s in S]); C0=np.array([cold[0][1][f] for f in F])
    r=o[n]={'meta':m,'nsteps':len(S),'steps_ok':[s[0] for s in S]==list(range(1,3001)),'cold_first':dict(zip(F,C0)),'cold_last':[cold[-1][0],cold[-1][1]],
     'restart_step1':dict(zip(F,A[0])),'step3000':dict(zip(F,A[-1])),'pass_abs':dict(zip(F,(A[-1]<=1e-8).tolist())),'pass_rel':dict(zip(F,(A[-1]/C0<=1e-8).tolist())),
     'Uy_at':{k:A[k-1,1] for k in (1,2,10,100,500,1000,1500,2000,2500,3000)},'Uy_min':[float(A[:,1].min()),int(A[:,1].argmin())+1],'Uy_le1e-8_steps':int((A[:,1]<=1e-8).sum()),
     'Uy_last500':[float(A[-500:,1].min()),float(A[-500:,1].max())],'all5_max_last500':dict(zip(F,A[-500:].max(0)))}
    a=json.load(open(pj));b=json.load(open(f'back_1840612/out/{n}_profiles.json'));r['pre_time']=a['time'];r['post_time']=b['time'];r['T']=T;r['U']={}
    for st in ('x0','x130'):
        z=np.array(a[st]['z']);zb=np.array(b[st]['z']);assert len(z)==len(zb)==m['nz'] and np.allclose(z,zb);s=z<=48+1e-9
        Ut=m['u_star']/.41*np.log((z+m['z0'])/m['z0']);q={}
        for k,p in (('pre',a),('post',b)):
            e=np.abs(np.array(p[st]['Ux'])/Ut-1)[s];q[k]=float(e.max());q[k+'_z']=float(z[s][e.argmax()])
        q['maxrel']=float(np.abs(np.array(b[st]['Ux'])/np.array(a[st]['Ux'])-1)[s].max());r['U'][st]=q
json.dump(o,open('back_1840612/g0r_read.json','w'),indent=1)
for n,r in o.items():
    print(n,{k:v for k,v in r.items() if k!='meta'})
