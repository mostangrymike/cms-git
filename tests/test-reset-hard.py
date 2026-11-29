#!/usr/bin/env python3
"""Host guards for RESET --hard routing, ref transaction, and preflight."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
UPD = (ROOT / "src" / "GITUPD.EXEC").read_text()
WT = (ROOT / "src" / "GITWT.EXEC").read_text()


def section(source, start, end):
    begin = source.index(start)
    finish = source.index(end, begin)
    return source[begin:finish]


ROUTER = section(GIT, "if command = 'RESET' then do", "if command = 'RESTORE' then do")
UPDATER = section(UPD, "if ref='PULL-HEAD' | ref='MERGE-HEAD' | ref='RESET-HEAD' then do",
                  "if ref='HEAD' then do")
PREFLIGHT = section(WT, "preflightpull:\n", "buildraw:\n")
PATHINDEX = section(WT, "pathindex:\n", "findpath:\n")

for token in ("translate(resetarg1)='--HARD'", "'RESET-HEAD'",
              "call resolveancestor resetarg2", "call localbranchtip resetbranch"):
    assert token in ROUTER, token
for token in ("resetmode=1", "if oldoid=newoid & resetmode=0",
              "if createmode=0 & resetmode=0", "'CHECK-RESET'",
              "'APPLY-RESET'", "say pullkind branch oldoid newoid",
              "GITUPD: new commit is unavailable"):
    assert token in UPDATER, token
for token in ("if pullhard=1 then do", "call readmergestate",
              "if pullhard=0 then do", "if pullhard=1 | newoid.ni\\=mapbase.pi"):
    assert token in PREFLIGHT, token
assert "resolvestart: procedure expose rs. objectfm" in GIT
assert "if mapcount>0 then workfm=mapfm.1" in WT
for source in (ROUTER, UPDATER, PREFLIGHT, PATHINDEX):
    for line in source.splitlines():
        assert len(line) <= 80, line


def q(value):
    return "'" + value.replace("'", "''") + "'"


def run(source, args):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "reset.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
    return result.returncode, result.stdout.splitlines()


OLD = "10" * 20
NEW = "20" * 20
OTHER = "30" * 20

router = ROUTER.replace(
    "'PIPE CMS EXEC GITVREF --FM' objectfm 'HEAD | STEM RESETHEAD.'",
    "resethead.0=1\n      resethead.1='refs/heads/main'\n      rc=0")
router = router.replace(
    "address command 'EXEC GITUPD --FM' objectfm 'RESET-HEAD',\n         resetbranch resetold resettarget",
    "say 'RESET' resetbranch resetold resettarget")
router = router.replace("'EXEC GITWT --FM' objectfm 'RESET' rest",
                        "say 'LOCAL' rest")
router = "parse arg rest\ncommand='RESET'\nobjectfm='B'\n" + router
router += f"""
resolveancestor:
 parse arg spec
 if spec='HEAD' then return '{NEW}'
 if spec='HEAD~1' then return '{OLD}'
 return 'ERROR'
validbranch:
 return 'OK'
localbranchtip:
 return '{OLD}'
"""
rc, output = run(router, ["--hard"])
assert rc == 0 and output == ["RESET main " + OLD + " " + NEW], output
rc, output = run(router, ["--HARD", "HEAD~1"])
assert rc == 0 and output == ["RESET main " + OLD + " " + OLD], output
rc, output = run(router, ["alpha"])
assert rc == 0 and output == ["LOCAL alpha"], output
rc, output = run(router, ["--hard", "HEAD", "extra"])
assert rc == 4 and output == ["Usage: GIT RESET --hard [revision]"], output
rc, output = run(router, ["--hard", "missing"])
assert rc == 8 and output == ["GIT: cannot resolve reset revision missing"], output

updater = UPDATER.replace(
    "if resetmode=1 then,\n  'EXEC GITWT --FM' objectfm 'CHECK-RESET' branch oldoid newoid\n else 'EXEC GITWT --FM' objectfm 'CHECK-PULL' branch oldoid newoid",
    "say 'CHECK' branch oldoid newoid\n rc=0")
updater = updater.replace(
    "if resetmode=1 then,\n  address command 'EXEC GITWT --FM' objectfm 'APPLY-RESET' branch oldoid newoid\n else address command 'EXEC GITWT --FM' objectfm 'APPLY-PULL',\n   branch oldoid newoid",
    "say 'APPLY' branch oldoid newoid\n rc=0")
updater = f"ref='RESET-HEAD'\nnewoid='main'\noldoid='{OLD}'\nextra='{NEW}'\nobjectfm='B'\ncurrent='{OTHER}'\n" + updater
updater += f"""
validref:
 return 'OK'
requirecommit:
 return 'OK'
readrefs:
 headref=branchref
 refcount=1
 refname.1=branchref
 refoid.1=current
 rr.0=2
 rr.1='REF2 1'
 rr.2='REF refs/heads/main 'current
 return 'OK'
writerefs:
 current=newoid
 return 'OK'
restore:
 current=oldoid
 say 'RESTORED' current
 return 'OK'
"""
rc, output = run(updater, [])
assert rc == 8 and output == ["GITUPD: stale local branch tip refs/heads/main"], output

updater = updater.replace(f"current='{OTHER}'", f"current='{OLD}'")
updater = updater.replace(f"oldoid='{OTHER}'", f"oldoid='{OLD}'")
rc, output = run(updater, [])
assert rc == 0 and output == [
    "CHECK main " + OLD + " " + NEW,
    "APPLY main " + OLD + " " + NEW,
    "RESET main " + OLD + " " + NEW,
], output

same = updater.replace(f"extra='{NEW}'", f"extra='{OLD}'")
rc, output = run(same, [])
assert rc == 0 and output == [
    "CHECK main " + OLD + " " + OLD,
    "APPLY main " + OLD + " " + OLD,
    "RESET main " + OLD + " " + OLD,
], output

failed = updater.replace("say 'APPLY' branch oldoid newoid\n rc=0",
                         "say 'APPLY' branch oldoid newoid\n rc=8")
rc, output = run(failed, [])
assert rc == 8 and output[-2:] == [
    "GITUPD: worktree update failed; restoring branch ref",
    "RESTORED " + OLD,
], output

preflight = "pullhard=1\npullold='COMMITOLD'\npullnew='COMMITNEW'\n" + PREFLIGHT
preflight += """
loadmap:
 return 'OK'
readmergestate:
 return mergestate
rootfor:
 parse arg rf
 if rf='COMMITOLD' then return 'ROOTOLD'
 return 'ROOTNEW'
collecttree:
 parse arg ct
 if ct='ROOTOLD' then do
  ccount=2
  cpath.1='61'
  coid.1='AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'
  cpath.2='676F6E65'
  coid.2='BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB'
 end
 else do
  ccount=2
  cpath.1='61'
  coid.1='CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC'
  cpath.2='6E6577'
  coid.2='DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD'
 end
 return 'OK'
readloose:
 parse arg rl
 readtype='BLOB'
 return 'OK'
blobrecords:
 rec.0=1
 rec.1='target'
 final=0
 return 'OK'
workoid:
 parse arg wo
 workcalls=workcalls+1
 return 'ERROR'
""" + PATHINDEX
fixture = (
    "mapcount=2\nworkcalls=0\nmergestate='ABSENT'\n"
    "pullhard=1\npullold='COMMITOLD'\npullnew='COMMITNEW'\n"
    "pullupdcount=0\npullremcount=0\npulladdcount=0\n"
    "mapbase.1='AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'\n"
    "mapstage.1='EEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEE'\n"
    "mapbase.2='BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB'\n"
    "mapstage.2='BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB'\n"
    "mappath.1='61'\nmappath.2='676F6E65'\n"
    "mapfn.1='MISSING'\nmapft.1='DATA'\nmapfm.1='B'\n"
    "mapfn.2='GONE'\nmapft.2='DATA'\nmapfm.2='B'\n"
    "call preflightpull\n"
    "say 'RC' result 'UPD' pullupdcount 'REM' pullremcount,\n"
    "    'ADD' pulladdcount 'WORK' workcalls\nexit 0\n" + preflight)
rc, output = run(fixture, [])
assert rc == 0 and output == ["RC OK UPD 1 REM 1 ADD 1 WORK 0"], output

normal = fixture.replace("pullhard=1", "pullhard=0")
rc, output = run(normal, [])
assert rc == 0 and output[0].startswith("GITWT: dirty or incomplete worktree blocks pull"), output
merging = fixture.replace("mergestate='ABSENT'", "mergestate='MERGE1'")
rc, output = run(merging, [])
assert rc == 0 and output == ["RC ERROR UPD 0 REM 0 ADD 0 WORK 0"], output

print("RESET HARD HOST TESTS PASS 12")
