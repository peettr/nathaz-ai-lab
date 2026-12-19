"""只读：从 Drive 流式解包，逐文件 md5 对 MANIFEST；不落盘。"""
import subprocess,tarfile,hashlib,json,time
B='gdfull:CRC_Archive/20261128_L26/';OUT='./26_Quick_Trials/06_Logs/CRC_cleanup_20261128/verify_drive_tars.jsonl'
N=['L26_11_fine_20261125','L26_11_fine_run2_20261125','L26_11_fine_run3_20261125','L26_11_fine_run4_20261125','L26_11_yplus_20261125','L26_11_yplus_ogrid_20261125','L26_11_figs_20261125','L26_16_XAI_20261108']
cat=lambda f:subprocess.run(['rclone','cat',B+f],capture_output=True,check=True).stdout
norm=lambda p:p.strip().lstrip('*').removeprefix('./')
for n in N:
    r=dict(root=n,start=time.strftime('%m-%d %H:%M:%S'))
    try:
        m={}
        for l in cat(n+'.MANIFEST.md5').decode().splitlines():
            h,p=l.split(None,1);m[norm(p)]=h
        want=cat(n+'.tar.md5').decode().split()[0]
        lk=[x for x in cat(n+'.links').decode().replace('\0','\n').splitlines() if ' -> ' in x]
        p=subprocess.Popen(['rclone','cat',B+n+'.tar.part000'],stdout=subprocess.PIPE)
        whole=hashlib.md5()
        class T:
            def read(s,k=-1):
                b=p.stdout.read(k);whole.update(b);return b
        ok=0;bad=[];seen=set();links=0
        with tarfile.open(fileobj=T(),mode='r|') as t:
            for e in t:
                if e.issym(): links+=1
                if e.islnk():  # 硬链接没有数据，记入 bad 由人看
                    bad.append('HARDLINK '+e.name)
                if not e.isfile(): continue
                h=hashlib.md5();f=t.extractfile(e)
                while b:=f.read(1<<20): h.update(b)
                k=norm(e.name);seen.add(k)
                if m.get(k)==h.hexdigest(): ok+=1
                else: bad.append(k)
        while b:=p.stdout.read(1<<20): whole.update(b)
        r.update(ok=ok,bad=len(bad),bad_list=bad[:20],manifest=len(m),missing=len(set(m)-seen),tar_md5_ok=whole.hexdigest()==want,symlinks_in_tar=links,links_listed=len(lk),rc=p.wait())
        r['PASS']=r['rc']==0 and not bad and ok==len(m) and r['missing']==0 and r['tar_md5_ok']
    except Exception as e: r.update(PASS=False,error=repr(e))
    r['end']=time.strftime('%m-%d %H:%M:%S');open(OUT,'a').write(json.dumps(r,ensure_ascii=False)+'\n');print(r,flush=True)
