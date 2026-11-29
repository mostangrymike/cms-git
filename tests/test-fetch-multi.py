#!/usr/bin/env python3
"""Host guards for multi-remote fetch and tracking-ref prune."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
FETCH = (ROOT / "src" / "GITFETCH.EXEC").read_text()
ROUTER = GIT[GIT.index("if command='FETCH' then do"):
              GIT.index("/* M273: fetch, verify", GIT.index("if command='FETCH' then do"))]
REMOTE = GIT[GIT.index("fetchremote: procedure"):
             GIT.index("head_validbranch: procedure", GIT.index("fetchremote: procedure"))]
for token in ("--ALL", "--PRUNE", "call fetchremote", "FETCH COMPLETE"):
    assert token in ROUTER, token
for token in ("GITFPACK", "GITFFAST", "GITUPD", "GITFETCH", "PRUNED"):
    assert token in REMOTE, token
assert "cmd='HEADS'" in FETCH
assert "say 'FETCH HEAD' advname.hri advoid.hri" in FETCH
for source in (ROUTER, REMOTE):
    for line in source.splitlines():
        assert len(line) <= 80, line

HAVE = "1" * 40
NEW = "2" * 40
OLDTRACK = "3" * 40
STALE = "4" * 40


def run(source):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "fetch.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    return result.returncode, result.stdout.splitlines()


router = ROUTER.replace(
    "'PIPE CMS EXEC GITREMOT --FM' objectfm ' | STEM FETCHREMOTES.'",
    "fetchremotes.0=2\n   fetchremotes.1='origin'\n   fetchremotes.2='upstream'\n   rc=0")
router = router.replace(
    "'PIPE CMS EXEC GITVREF --FM' objectfm 'HEAD | STEM FETCHHEAD.'",
    "fetchhead.0=1\n   fetchhead.1='refs/heads/main'\n   rc=0")
router = "parse arg rest\ncommand='FETCH'\nobjectfm='B'\n" + router
router += """
exit 0
validremotename:
 return 'OK'
validbranch:
 return 'OK'
fetchremote:
 parse arg name,branch,prune
 say 'REMOTE' name branch prune
 return 'OK'
"""
# The router exits before helper labels on every path.
for args, expected in (
    (["--all", "--prune"], ["REMOTE origin main 1", "REMOTE upstream main 1",
                            "FETCH COMPLETE 2 PRUNE 1"]),
    (["origin"], ["REMOTE origin main 0", "FETCH COMPLETE 1 PRUNE 0"]),
):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "router.rexx"
        path.write_text(router)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path), *args], capture_output=True,
                                text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == expected, result.stdout

remote = REMOTE.replace(
    "    'STATE' fpack 'PACK' objectfm\n    if rc\\=28 then return 'ERROR'",
    "    rc=28\n    if rc\\=28 then return 'ERROR'")
remote = remote.replace("'STATE' fpack 'PACK' objectfm", "frc1=28")
remote = remote.replace("'STATE' fpack 'META' objectfm", "frc2=28")
remote = remote.replace("'STATE' findex 'INDEX' objectfm", "frc3=28")
remote = remote.replace("frc1=rc", "frc1=28")
remote = remote.replace("frc2=rc", "frc2=28")
remote = remote.replace("frc3=rc", "frc3=28")
remote = re.sub(r"'PIPE CMS' frcmd '\| STEM FREMOTEOUT\.'",
                "fremoteout.0=1\n   fremoteout.1='REMOTE-DATA origin github.com owner/repo'\n   rc=0",
                remote)
remote = re.sub(r"'PIPE CMS' ffetchcmd '\| STEM FFETCHOUT\.'",
                "call fetchoutstub\n   rc=0", remote)
remote = re.sub(r"'PIPE CMS' fheadcmd '\| STEM FHEADS\.'",
                "call headsstub\n   rc=0", remote)
remote = remote.replace("'EXEC GITFFAST' fpack objectfm",
                        "say 'IMPORT' fpack\n   rc=0")
remote = remote.replace(
    "'EXEC GITUPD --FM' objectfm ftracking fnew fold",
    "say 'TRACK' ftracking fnew fold\n   rc=0")
remote = remote.replace(
    "'EXECIO * DISKR GITREF2 REPO' objectfm '1 (STEM FPRUNEREFS. FINIS'",
    "call prunerefsout")
remote = re.sub(
    r"'EXEC GITUPD --FM' objectfm fpref,\n\s*"
    r"'0000000000000000000000000000000000000000' fpold",
    "rc=0", remote)
driver = (
    f"objectfm='B'\nfetchserial=1\ncall fetchremote 'origin','main',1\n"
    "say 'RESULT' result\nexit 0\n"
)
stubs = f"""
readbridge:
 bridgehost='bridge'
 bridgeport='8443'
 return 'OK'
reftip:
 parse arg rr
 if rr='refs/remotes/origin/main' then return '{OLDTRACK}'
 if rr='refs/remotes/origin/stale' then return '{STALE}'
 return '{HAVE}'
freespace:
 return 200000
fetchoutstub:
 ffetchout.0=1
 ffetchout.1='FETCH PACK VERIFIED origin refs/heads/main {NEW} F000001 BYTES 4096 OBJECTS 3'
 return 'OK'
headsstub:
 fheads.0=4
 fheads.1='FETCH HEAD refs/heads/main {NEW}'
 fheads.2='FETCH HEAD refs/heads/keep {HAVE}'
 fheads.3='FETCH ADVERTISEMENT REFS 2'
 fheads.4='M169 FETCH DISCOVERY PASS'
 return 'OK'
prunerefsout:
 fprunerefs.0=4
 fprunerefs.1='REF2 1'
 fprunerefs.2='HEAD refs/heads/main'
 fprunerefs.3='REF refs/remotes/origin/main {OLDTRACK}'
 fprunerefs.4='REF refs/remotes/origin/stale {STALE}'
 rc=0
 return 'OK'
"""
rc, output = run(driver + remote + stubs)
assert rc == 0, output
assert output == [
    "IMPORT F000001",
    "TRACK refs/remotes/origin/main " + NEW + " " + OLDTRACK,
    "PRUNED refs/remotes/origin/stale " + STALE,
    "FETCHED origin refs/heads/main " + NEW,
    "RESULT OK",
], output

failed = (driver + remote + stubs).replace(
    "ffetchout.1='FETCH PACK VERIFIED origin refs/heads/main " + NEW +
    " F000001 BYTES 4096 OBJECTS 3'\n return 'OK'",
    "ffetchout.1='bad'\n rc=8\n return 'ERROR'")
rc, output = run(failed)
assert rc == 0 and output == ["RESULT ERROR"], output

print("MULTI-REMOTE FETCH HOST TESTS PASS 3")
