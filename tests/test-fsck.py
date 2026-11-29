#!/usr/bin/env python3
"""Host guard for the read-only loose/PACK/ref FSCK orchestrator."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
FAST = (ROOT / "src" / "GITFFAST.EXEC").read_text()
FIN = (ROOT / "src" / "GITFIN.C").read_text()
START = "if command = 'FSCK' then do"
END = "if command = 'FETCH-DISCOVER' then do"
BLOCK = GIT[GIT.index(START):GIT.index(END, GIT.index(START))]
for token in ("LISTFILE * GITOBJ", "LISTFILE * PACK", "GITFFAST SWEEP",
              "GITFFAST PACKCHECK", "VERIFY-OBJECT", "FSCK PASS"):
    assert token in BLOCK, token
assert "validref:\n procedure" in GIT
for token in ("GITFIN SWEEP", "GITFIN PACKCHECK", "OIDIN", "PACKIN"):
    assert token in FAST, token
for token in ("sweep_loose", "verify_loose_file", "FAST PACK CHECK PASS",
              "loose_object_size", "realloc"):
    assert token in FIN, token
assert "malloc((size_t)OBJMAXSZ)" not in FIN
for line in BLOCK.splitlines():
    assert len(line) <= 80, line

source = BLOCK.replace("'SET CMSTYPE HT'", "").replace("'SET CMSTYPE RT'", "")
source = source.replace("'LISTFILE * GITOBJ' objectfm '(STACK'", "call listloose")
source = source.replace("'LISTFILE * PACK' objectfm '(STACK'", "call listpacks")
source = source.replace("'STATE' fslistfn 'LIST' objectfm", "call liststate")
source = source.replace(
    "'EXECIO' fscount 'DISKW' fslistfn 'LIST' objectfm,\n"
    "      '1 (STEM FSOBJECT. FINIS'", "rc=0")
source = source.replace("'EXEC GITFFAST SWEEP' objectfm fslistfn",
                        "call checksweep")
source = source.replace("'EXEC GITFFAST PACKCHECK' objectfm fsfn",
                        "call checkpack fsfn")
source = source.replace(
    "'EXECIO * DISKR GITREF2 REPO' objectfm '1 (STEM FSREFS. FINIS'",
    "call refsout")
source = source.replace("'PIPE CMS' fsvcmd '| STEM FSVERIFY.'",
                        "call verifyobject")
driver = (
    "parse arg rest\ncommand='FSCK'\nobjectfm='B'\nrest=''\n"
    "badlist=0\nfailpack=0\nfailref=0\n"
)
stubs = """
listloose:
 if badlist=1 then queue 'BAD GITOBJ B'
 else do
  queue 'AAAAAAAA GITOBJ   B1'
  queue 'BBBBBBBB GITOBJ   B1'
 end
 rc=0
 return 'OK'
listpacks:
 queue 'M304PK PACK   B1'
 rc=0
 return 'OK'
liststate:
 rc=28
 return 'OK'
checksweep:
 say 'SWEEP'
 rc=0
 return 'OK'
checkpack:
 parse arg pf
 say 'PACK' pf
 if failpack=1 then rc=8
 else rc=0
 return 'OK'
refsout:
 fsrefs.0=3
 fsrefs.1='REF2 1'
 fsrefs.2='HEAD refs/heads/main'
 fsrefs.3='REF refs/heads/main AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
 rc=0
 return 'OK'
verifyobject:
 fsverify.0=1
 if failref=1 then do
  fsverify.1='bad'
  rc=8
 end
 else do
  fsverify.1=fsoid 'OK'
  rc=0
 end
 return 'OK'
validref:
 return 'OK'
"""
program = driver + source + "exit 0\n" + stubs


def run(program):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "fsck.rexx"
        path.write_text(program)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    return result.returncode, result.stdout.splitlines()


rc, output = run(program)
assert rc == 0, output
assert output[0].startswith("FSCK LIST FSCK"), output
assert output[1:] == [
    "SWEEP", "PACK M304PK", "FSCK LOOSE OBJECTS VERIFIED 2",
    "FSCK PACKS VERIFIED 1", "FSCK REFS VERIFIED 1", "FSCK PASS",
], output

for old, new, expected in (
    ("badlist=0", "badlist=1", "GIT FSCK: invalid loose-object inventory record"),
    ("failpack=0", "failpack=1", None),
    ("failref=0", "failref=1", "GIT FSCK: ref target verification failed refs/heads/main"),
):
    rc, output = run(program.replace(old, new, 1))
    assert rc == 8, output
    if expected is not None:
        assert expected in output, output

print("FSCK HOST GUARDS PASS 4")
