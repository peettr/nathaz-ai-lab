import subprocess
p=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,memory.free','--format=csv,noheader'],capture_output=True,text=True)
assert p.returncode==0 and 'A100' in p.stdout,p.stderr
print('GPU_A100_OK',p.stdout.strip(),flush=True)
