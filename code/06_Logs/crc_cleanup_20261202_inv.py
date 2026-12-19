import os,time,subprocess,re
G='/groups/kareem/[用户]'
pat=re.compile(r'(R23|r23|R233|gc37|lab_K|IanDiag|convective|aiwp|stormcast|b2_design|r237|initsrc|ai_weather|AIWX|wx_)',re.I)
cands=[]
for base in (G, G+'/WRF/petw_runs', G+'/WRF', G+'/CM1'):
    if not os.path.isdir(base): continue
    for n in sorted(os.listdir(base)):
        p=os.path.join(base,n)
        if pat.search(n) and p not in cands: cands.append(p)
def du(p):
    try: return int(subprocess.run(['du','-sb',p],capture_output=True,text=True,timeout=120).stdout.split()[0])
    except Exception as e: return -1
for p in cands:
    s=du(p)
    if s<0: print('ERR',p); continue
    nw=nr=0; newest=0
    for r,ds,fs in os.walk(p):
        for f in fs:
            if f.startswith('wrfout'): nw+=1
            if f.startswith('wrfrst') or 'restart' in f or 'checkpoint' in f: nr+=1
            try: newest=max(newest,os.lstat(os.path.join(r,f)).st_mtime)
            except: pass
    print('%s\t%d\t%.2fGB\twrfout=%d\trst=%d\tnewest=%s'%(p,s,s/1e9,nw,nr,time.strftime('%m-%d',time.localtime(newest)) if newest else '-'))
