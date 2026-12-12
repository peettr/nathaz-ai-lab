import subprocess
cmd='cd /content && V=v1.75.2 && curl -fsSLO https://downloads.rclone.org/$V/rclone-$V-linux-amd64.zip && curl -fsSL https://downloads.rclone.org/$V/SHA256SUMS | grep "rclone-$V-linux-amd64.zip" | sha256sum -c - && unzip -oq rclone-$V-linux-amd64.zip && install -m 755 rclone-$V-linux-amd64/rclone /usr/local/bin/rclone && rclone version'
r=subprocess.run(['bash','-c',cmd],capture_output=True,text=True,timeout=240)
print('RC',r.returncode,'OUT',r.stdout[-400:],'ERR',r.stderr[-400:])
