#!/usr/bin/env python3
"""Host guards for persisted shallow roots and upload-pack capture."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
POST = (ROOT / "src" / "GITPOST.EXEC").read_text()
VREF = (ROOT / "src" / "GITVREF.EXEC").read_text()

for token in ("if command = 'SHALLOW-SET' then do",
              "if command = 'SHALLOW-LIST' then do",
              "ns.15='GITSHAL REPO'", "do nsi=1 to 15"):
    assert token in GIT, token
for token in ("shallowoid.shallows", "DISKW GITSHAL REPO",
              "shallowoid.shallows=shoid", "SHAL1 "):
    assert token in POST, token
for token in ("shallowmarked:", "STATE GITSHAL REPO", "return 'SHALLOW'",
              "LOG MISSING PARENT NOT MARKED SHALLOW"):
    assert token in VREF, token

START = "if left(ppay,14)='7368616C6C6F77' then do"
END = "else if left(ppay,18)='756E7368616C6C6F77' then,"
block = POST[POST.index(START):POST.index(END, POST.index(START))]

PROGRAM = """
parse arg hex
shallows=0
drop shallowoid.
ppay=hex
call parseband
say 'RC' result
say 'N' shallows
if symbol('SHALLOWOID.1')='VAR' then say 'OID' shallowoid.1
exit 0
parseband:
""" + block + """return 'OK'
asciitocms:
 parse arg ah
 if length(ah)//2\\=0 then return 'ERROR'
 return x2c(ah)
"""


def run(payload):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "shallow.rexx"
        path.write_text(PROGRAM)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path), payload.hex().upper()],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
    return result.returncode, result.stdout.splitlines()


oid = "ab" * 20
rc, output = run(("shallow " + oid + "\n").encode("ascii"))
assert rc == 0, output
assert output == ["RC OK", "N 1", "OID " + oid.upper()], output

# GitHub omits the trailing LF on a shallow pkt-line.
rc, output = run(("shallow " + oid).encode("ascii"))
assert rc == 0, output
assert output == ["RC OK", "N 1", "OID " + oid.upper()], output

rc, output = run(("shallow " + oid + "x\n").encode("ascii"))
assert rc == 0, output
assert output == ["RC ERROR", "N 1"], output

print("SHALLOW ROOTS HOST GUARDS PASS 3")
