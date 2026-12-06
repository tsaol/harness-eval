#!/usr/bin/env python3
"""Copy a local file or dir to the eval box via SSM send-command only (no SSH/S3).
usage: xpush.py LOCAL_PATH REMOTE_DIR   -> extracts LOCAL_PATH's basename into REMOTE_DIR (as $EVAL_USER, default ec2-user)"""
import sys, os, io, tarfile, base64, subprocess, uuid, shlex
U = shlex.quote(os.environ.get("EVAL_USER", "ec2-user"))  # the normal user on the box (Amazon Linux default)
src, dst = sys.argv[1], sys.argv[2]; qd = shlex.quote(dst)
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode='w:gz') as t: t.add(src, arcname=os.path.basename(src.rstrip('/')))
b = base64.b64encode(buf.getvalue()).decode(); tmp = f'/tmp/xpush-{uuid.uuid4().hex}.b64'; CH = 24000
rx = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rx.sh')
def run(c, t=300):
    out = subprocess.run([rx, c, str(t)], capture_output=True, text=True).stdout
    if not out.startswith('Success'): sys.exit('remote failed: ' + out[:500])
    return out
for i in range(0, len(b), CH): run(f"printf %s '{b[i:i+CH]}' >> {tmp}")
print(run(f"set -e; sudo -u {U} mkdir -p {qd}; base64 -d {tmp} | sudo -u {U} tar xzf - --no-same-owner -C {qd}; rm -f {tmp}; echo pushed {len(b)} b64 chars to {qd}").split('\t',1)[1].strip())
