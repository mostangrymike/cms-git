#!/usr/bin/env python3
"""Execute push lease/delete policy branches without network or CMS I/O."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PUSH = (ROOT / "src" / "GITPUSH.EXEC").read_text()
START = "/* Check if remote already has this tip. */"
END = "/* Enumerate objects reachable from local tip"
POLICY = PUSH[PUSH.index(START):PUSH.index(END, PUSH.index(START))]
for token in ("force-with-lease expectation is stale", "deletecapable",
              "remote ref is not advertised", "remote does not advertise delete-refs"):
    assert token in POLICY, token
for line in POLICY.splitlines():
    assert len(line) <= 80, line

ZERO = "0" * 40
REMOTE = "1" * 40
LOCAL = "2" * 40
TRACK = "3" * 40
LEASE = "4" * 40


def run(mode, *, remotehas=1, remoteoid=REMOTE, trackold=TRACK,
        leaseoid="", deletecapable=1):
    source = (
        f"pushmode='{mode}'\nremotehas={remotehas}\nremoteadoid='{remoteoid}'\n"
        f"localtip='{LOCAL}'\nlocalbranch='refs/heads/main'\n"
        f"trackold='{trackold}'\nleaseoid='{leaseoid}'\n"
        f"deletecapable={deletecapable}\nzeros='{ZERO}'\n"
        f"refcount={remotehas}\nadvref.1='refs/heads/main'\n"
        f"advid.1='{remoteoid}'\nobjectfm='B'\n" + POLICY +
        "say 'POLICY OK'\nexit 0\n"
    )
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "policy.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    return result.returncode, result.stdout.splitlines()


rc, output = run("LEASE", trackold=REMOTE)
assert rc == 0 and output == ["POLICY OK"], output
rc, output = run("LEASE", leaseoid=REMOTE)
assert rc == 0 and output == ["POLICY OK"], output
rc, output = run("LEASE", trackold=TRACK)
assert rc == 8 and output[:2] == [
    "GIT PUSH: force-with-lease expectation is stale",
    f"GIT PUSH: expected {TRACK} advertised {REMOTE}",
], output
rc, output = run("DELETE")
assert rc == 0 and output == ["POLICY OK"], output
rc, output = run("DELETE", remotehas=0)
assert rc == 8 and output == [
    "GIT PUSH: remote ref is not advertised refs/heads/main"], output
rc, output = run("DELETE", deletecapable=0)
assert rc == 8 and output == ["GIT PUSH: remote does not advertise delete-refs"], output

# Wire command and tracking update keep the remote CAS and zero delete target.
assert "if remotehas=1 then oldoid=remoteadoid" in PUSH
assert "if pushmode='DELETE' then newpushoid=zeros" in PUSH
assert "translate(newpushoid,'abcdef','ABCDEF')||' '||localbranch" in PUSH
assert "'EXEC GITUPD --FM' objectfm trackingref newtrackoid trackold" in PUSH
assert "if pushmode='DELETE' then newtrackoid=zeros" in PUSH

print("PUSH LEASE/DELETE HOST TESTS PASS 7")
