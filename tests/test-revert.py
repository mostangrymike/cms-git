#!/usr/bin/env python3
"""Execute the shared cherry-pick/revert router with CMS I/O stubbed."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
WT = (ROOT / "src" / "GITWT.EXEC").read_text()
START = "if command='CHERRY-PICK' | command='REVERT' then do"
END = "/* M308: single-slot stash"
BLOCK = GIT[GIT.index(START):GIT.index(END, GIT.index(START))]
assert "replaystack='REVERT-STACK'" in BLOCK
assert "queue cpparent\n      queue cpoid" in BLOCK
assert "if command='CHERRY-PICK' & cpoid=cptip" in BLOCK
assert "command='REVERT-STACK'" in WT
assert "mergeactive=3" in WT
for line in BLOCK.splitlines():
    assert len(line) <= 80, line

OID = "10" * 20
TIP = "20" * 20
PARENT = "30" * 20
COMMIT = "40" * 20


def run(command, *, parents=1, replay_rc=0, message=""):
    source = BLOCK.replace("'SET CMSTYPE HT'", "").replace("'SET CMSTYPE RT'", "")
    source = re.sub(r"'STATE GITMERG MERGE' objectfm\n\s+cpstate=rc",
                    "cpstate=28", source)
    source = re.sub(
        r"'PIPE CMS EXEC GITVREF --FM' objectfm 'HEAD \| STEM CPHOUT\.'",
        "cphout.0=1\n    cphout.1='refs/heads/main'\n    rc=0", source)
    source = re.sub(
        r"'PIPE CMS EXEC GIT --FM' objectfm 'COMMIT-INFO' cpoid,\n\s*'\| STEM CPINFO\.'",
        "call commitinfostub\n    rc=0", source)
    source = source.replace("'MAKEBUF'", "cpbuf=0")
    source = source.replace("'DROPBUF' cpbuf", "rc=0")
    source = source.replace("'PIPE CMS' replaycmd", "call capturereplay")
    source = source.replace(
        "'EXEC GITUPD --FM' objectfm 'MERGE-HEAD' cpbranch cptip cpcommit",
        "say 'UPDATE' cpbranch cptip cpcommit")
    args = OID + (" -m " + message if message else "")
    driver = (f"parse arg rest\ncommand='{command}'\nobjectfm='B'\n"
              f"rest='{args}'\nparentcount={parents}\nreplayrc={replay_rc}\n")
    stubs = f"""
validbranch:
 return 'OK'
localbranchtip:
 return '{TIP}'
commitinfostub:
 cpinfo.0=parentcount+1
 cpinfo.1='COMMIT-INFO PARENTS 'parentcount
 do cpi=1 to parentcount
  slot=cpi+1
  cpinfo.slot='COMMIT-INFO PARENT {PARENT}'
 end
 return 'OK'
capturereplay:
 do queued()
  parse pull qline
  say 'QUEUE' qline
 end
 cpcommitout.0=1
 cpcommitout.1='COMMIT-STAGED COMMIT {COMMIT}'
 rc=replayrc
 return 'OK'
"""
    # Numeric compound tails are literal and safe; no indirect tail is needed.
    source = driver + source + stubs
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "revert.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    return result.returncode, result.stdout.splitlines()


rc, output = run("REVERT")
assert rc == 0, output
assert output == [
    "QUEUE main",
    "QUEUE " + TIP,
    "QUEUE " + PARENT,
    "QUEUE " + OID,
    "QUEUE -T 0 -Z +0000 -M Revert_" + OID,
    "UPDATE main " + TIP + " " + COMMIT,
    "REVERT COMPLETE " + OID + " " + TIP + " " + COMMIT,
], output

rc, output = run("CHERRY-PICK")
assert rc == 0, output
assert output[2:5] == ["QUEUE " + OID, "QUEUE " + PARENT,
                       "QUEUE -T 0 -Z +0000 -M Cherry_pick_" + OID], output

rc, output = run("REVERT", parents=0)
assert rc == 8 and output == [
    "GIT REVERT: only single-parent commits are supported"], output
rc, output = run("REVERT", parents=2)
assert rc == 8 and output == [
    "GIT REVERT: only single-parent commits are supported"], output
rc, output = run("REVERT", replay_rc=12)
assert rc == 8 and output[-1] == (
    "GIT REVERT: conflicts or structural changes are not supported"), output
rc, output = run("REVERT", message="custom_message")
assert rc == 0 and "QUEUE -T 0 -Z +0000 -M custom_message" in output, output

print("REVERT HOST TESTS PASS 6")
