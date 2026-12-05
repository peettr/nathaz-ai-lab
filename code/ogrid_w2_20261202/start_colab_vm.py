import pathlib, subprocess, tarfile
p=pathlib.Path('/content/w2');p.mkdir(exist_ok=False)
with tarfile.open('/content/r501-w2-input.tgz') as f: f.extractall(p,filter='data')
with (p/'worker.log').open('wb') as log:
    proc=subprocess.Popen(['bash','-c','timeout -k 10s 840s bash mesh_worker.sh; rc=$?; mkdir -p out; cp worker.log out/worker.log; printf "%s\\n" "$rc" > out/mesh.exitcode; printf "done\\n" > mesh.done'],cwd=p,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,stdin=subprocess.DEVNULL)
print('worker PID',proc.pid)
