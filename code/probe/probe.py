from pathlib import Path
import hashlib,os,socket,stat,subprocess,tarfile,shutil
p=Path('/tmp/1934264.1.hpc/v5-spool-3eg4n4qv/read1.tar')
def check(ok):
    if not ok: raise RuntimeError('probe guard')
def floor(): check(shutil.disk_usage('/groups/kareem').free>=450000000000)
def digest(f,out=None):
    h=hashlib.sha256()
    for data in iter(lambda:f.read(8388608),b''):
        h.update(data)
        if out:
            floor(); out.write(data)
    return h.hexdigest()
if __name__=='__main__':
    check(socket.gethostname().split('.')[0]=='d24cepyc071')
    check(Path.cwd()==Path('/groups/kareem/[用户]/R50_1_w2_prod_20261203/A0/r2_probe_090c0956'))
    floor()
    try:
        for d in (p.parent.parent,p.parent):
            st=d.lstat(); check(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid())
        st=p.lstat()
    except FileNotFoundError as e:
        print('ABSENT',e.filename); raise SystemExit(0)
    check(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_size==1216573440)
    with p.open('rb') as f:
        check(os.path.samestat(st,os.fstat(f.fileno())))
        with tarfile.open(fileobj=f,mode='r:') as t:
            names={m.name.lstrip('./').removesuffix('.gz') for m in t if m.isfile() and m.size}
        check(all('processor%d/414.32631115575055/%s'%(i,k) in names for i in range(48) for k in ('U','p','UMean','pMean','UPrime2Mean','pPrime2Mean','uniform/functionObjects/functionObjectProperties')))
        check(int(subprocess.check_output(['du','-sb','.']).split()[0])<1900000)
        f.seek(0); floor()
        with open('read1.tar','xb') as o:
            h=digest(f,o); o.flush(); os.fsync(o.fileno())
    with open('read1.tar','rb') as v: check(digest(v)==h)
    print('RESCUED',h,st.st_size)
