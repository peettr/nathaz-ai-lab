import subprocess,os
os.makedirs('/content/l2612-P1',exist_ok=True)
subprocess.Popen("nohup python /content/l2612-P1/chain_P1.py > /content/l2612-P1/chain.out 2>&1 &",shell=True)
print("launched",flush=True)
