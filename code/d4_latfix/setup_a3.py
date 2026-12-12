import pathlib,subprocess
pathlib.Path('/content/d4_a3').mkdir(exist_ok=True)
r=subprocess.run(['python','-m','pip','-q','install','netCDF4'],capture_output=True,text=True)
print('INSTALL_RC',r.returncode,r.stderr[-500:])
print('GPU',subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip())
