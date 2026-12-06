#!/usr/bin/env python3
"""Fetch a remote file or dir from the eval box via SSM send-command only.
usage: xpull.py REMOTE_PATH LOCAL_DIR   (remote read as $EVAL_USER, default ec2-user; dirs are tarred)"""
import sys, os, io, tarfile, base64, subprocess, uuid, shlex
U = shlex.quote(os.environ.get("EVAL_USER", "ec2-user"))  # the normal user on the box (Amazon Linux default)
src, dst = sys.argv[1], sys.argv[2]; qdir, qbase = shlex.quote(os.path.dirname(src) or '.'), shlex.quote(os.path.basename(src)); rx = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rx.sh'); tmp = f'/tmp/xpull-{uuid.uuid4().hex}.b64'
def run(c, t=600):
    out = subprocess.run([rx, c, str(t)], capture_output=True, text=True).stdout
    if not out.startswith('Success'): sys.exit('remote failed: ' + out[:500])
    return out.split('\t', 1)[1]
n = int(run(f"set -e; cd {qdir}; sudo -u {U} tar czf - {qbase} | base64 -w0 > {tmp}; stat -c %s {tmp}").split()[0])
CH = 20000; parts = []
for i in range(0, n, CH): parts.append(run(f"tail -c +{i+1} {tmp} | head -c {CH}").split('\t')[0].strip())
run(f"rm -f {tmp}")
data = base64.b64decode(''.join(parts)); os.makedirs(dst, exist_ok=True)
tf = tarfile.open(fileobj=io.BytesIO(data), mode='r:gz')
if hasattr(tarfile, 'data_filter'): tf.extractall(dst, filter='data')   # no path traversal from the box
else:
    root = os.path.realpath(dst)
    for m in tf.getmembers():
        t = os.path.realpath(os.path.join(dst, m.name))
        if not (t == root or t.startswith(root + os.sep)) or m.issym() or m.islnk() or m.isdev(): sys.exit('unsafe tar member: ' + m.name)
    tf.extractall(dst)
print('pulled', len(data), 'bytes to', dst)
