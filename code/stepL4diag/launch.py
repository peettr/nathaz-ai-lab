import subprocess,os
os.makedirs('/content/l2612-diag',exist_ok=True)
subprocess.Popen("nohup python /content/l2612-diag/chain.py > /content/l2612-diag/chain.out 2>&1 &",shell=True);print("launched",flush=True)
