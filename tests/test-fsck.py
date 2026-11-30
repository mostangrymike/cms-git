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
source = source.replace("'PIPE CMS EXEC GITFFAST PACKCHECK' objectfm fsfn '| STEM FSPC.'",
                        "call checkpack fsfn")
source = source.replace(
    "'PIPE CMS EXEC GIT --FM' objectfm 'PACK-READ' fsixoid,\n                  '| STEM FSPR.'",
    "call fsckpackread fsixoid")
source = source.replace("'STATE' fsfn 'OIDX' objectfm", "call oidxstate")
source = source.replace(
    "'EXECIO * DISKR' fsfn 'OIDX' objectfm '1 (STEM FSIH. FINIS'",
    "call oidxread")
source = source.replace("'STATE GITSHAL REPO' objectfm", "call shalstate")
source = source.replace("'EXECIO * DISKR GITSHAL REPO' objectfm '1 (STEM FSSH. FINIS'",
                        "call shalread")
source = source.replace(
    "'EXECIO * DISKR GITREF2 REPO' objectfm '1 (STEM FSREFS. FINIS'",
    "call refsout")
source = source.replace("'PIPE CMS' fsvcmd '| STEM FSVERIFY.'",
                        "call verifyobject")
source = source.replace(
    "'EXECIO 1 DISKR' fsobject.fsi 'GITOBJ' objectfm '(STEM FSO1.'",
    "call looseoid fsobject.fsi")
driver = (
    "parse arg rest\ncommand='FSCK'\nobjectfm='B'\nrest=''\n"
    "badlist=0\nfailpack=0\nfailref=0\noidxmode=0\nshalmode=0\n"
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
 else do
  fspc.0=2
  fspc.1='FAST PACK CHECK PASS OBJECTS 9 ORDINARY 9 OFS 0 REF 0'
  fspc.2='FAST MAX REPR 190 COMPRESSED 136 RESULT 190 CACHED 631 PEAK 0'
  rc=0
 end
 return 'OK'
oidxread:
 if oidxmode=1 then do
  fsih.0=1
  fsih.1='IDX1 8'
 end
 else do
  fsih.0=10
  fsih.1='IDX1 9'
  do i=2 to 10
   fsih.i='IDX '||copies(d2x(i),40) '0 0'
  end
 end
 rc=0
 return 'OK'
oidxstate:
 if oidxmode=0 then rc=28
 else rc=0
 return 'OK'
shalread:
 fssh.0=2
 fssh.1='SHAL1 1'
 if shalmode=1 then fssh.2='OID zzz'
 else fssh.2='OID '||copies('A',40)
 rc=0
 return 'OK'
shalstate:
 if shalmode=0 then rc=28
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
looseoid:
 parse arg lfn
 fso1.0=1
 fso1.1='OID '||copies(lfn,5)
 rc=0
 return 'OK'
fsckpackread:
 parse arg proid
 fspr.0=1
 fspr.1='PACK-READ PASS'
 rc=0
 return 'OK'
readobject: procedure expose storedoid objtype datahex objectfm
 parse upper arg oid
 storedoid=oid
 objtype='BLOB'
 datahex=c2x('x')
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
assert "FSCK REACHABLE OBJECTS" in '\n'.join(output), output
assert "FSCK DANGLING LOOSE" in '\n'.join(output), output
assert "FSCK LOOSE OBJECTS VERIFIED 2" in output, output
assert "FSCK PACKS VERIFIED 1" in output, output
assert "FSCK PASS" in output, output

for old, new, expected in (
    ("badlist=0", "badlist=1", "GIT FSCK: invalid loose-object inventory record"),
    ("failpack=0", "failpack=1", None),
    ("failref=0", "failref=1", "GIT FSCK: ref target verification failed refs/heads/main"),
):
    rc, output = run(program.replace(old, new, 1))
    assert rc == 8, output
    if expected is not None:
        assert expected in output, output

for setting, expected in (
    ("oidxmode=1", "GIT FSCK: compact index count does not match PACK"),
    ("shalmode=1", "GIT FSCK: invalid shallow root OID"),
):
    rc, output = run(program.replace("oidxmode=0", setting, 1)
                     if setting.startswith("oidx") else
                     program.replace("shalmode=0", setting, 1))
    assert rc == 8, output
    assert expected in '\n'.join(output), output

rc, output = run(program.replace("oidxmode=0", "oidxmode=2", 1))
assert rc == 0, output
assert "FSCK INDEX M304PK 9" in output, output

print("FSCK HOST GUARDS PASS 7")
