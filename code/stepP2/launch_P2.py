import subprocess,os
os.makedirs('/content/l2612-P2',exist_ok=True)
subprocess.Popen("nohup python /content/l2612-P2/chain_P2.py > /content/l2612-P2/chain.out 2>&1 &",shell=True);print("launched",flush=True)
