import subprocess,os
os.makedirs('/content/l2612-P2S',exist_ok=True)
subprocess.Popen("nohup python /content/l2612-P2S/chain_P2S.py > /content/l2612-P2S/chain.out 2>&1 &",shell=True);print("launched",flush=True)
