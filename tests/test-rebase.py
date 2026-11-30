#!/usr/bin/env python3
"""Host guards for bounded non-interactive rebase and abort state."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
WT = (ROOT / "src" / "GITWT.EXEC").read_text()


def section(source, start, end):
    begin = source.index(start)
    finish = source.index(end, begin)
    return source[begin:finish]


BLOCK = section(GIT, "if command = 'REBASE' then do", "if command = 'BLAME' then do")
LIST = section(GIT, "rebaselist: procedure", "resolvestart: procedure")
READER = section(WT, "readrebasestate:\n", "clearrebasestate:\n")
WRITER = section(WT, "writerebasestate:\n", "readrebasestate:\n")
for token in ("REBASE-INIT-STACK", "REBASE-CLEAR", "RESET --hard",
              "call rebaselist", "rebcount>16", "replay failed; rollback failed"):
    assert token in BLOCK, token
for token in ("rblcount>16", "rbldeclared\\=1", "rblist.rblcount=rblcurrent"):
    assert token in LIST, token
for token in ("STATE GITREB TMP", "RENAME GITREB TMP", "call readrebasestate"):
    assert token in WRITER, token
for token in ("REBASE1", "rrs.0\\=recount+7", "recommit.rei"):
    assert token in READER, token
for source in (BLOCK, LIST, READER, WRITER):
    for line in source.splitlines():
        assert len(line) <= 80, line

TIP = "01" * 20
C2 = "02" * 20
BASE = "03" * 20
UPSTREAM = "04" * 20


def run(source, args=()):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "rebase.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
    return result.returncode, result.stdout.splitlines()


# Exact first-parent enumerator, oldest first.
list_source = LIST.replace("'PIPE CMS' rblcmd '| STEM RBLINFO.'",
                           "call readinfo rblcurrent\n      rc=0")
list_source = (f"objectfm='B'\ncall rebaselist '{TIP}','{BASE}'\n"
               "say 'COUNT' result\ndo i=1 to result\n say 'OID' rblist.i\nend\n"
               "exit 0\n" + list_source + f"""
readinfo: procedure expose rblinfo. rc
 parse arg ci
 if ci='{TIP}' then do
  rblinfo.0=2
  rblinfo.1='COMMIT-INFO PARENTS 1'
  rblinfo.2='COMMIT-INFO PARENT {C2}'
 end
 else if ci='{C2}' then do
  rblinfo.0=2
  rblinfo.1='COMMIT-INFO PARENTS 1'
  rblinfo.2='COMMIT-INFO PARENT {BASE}'
 end
 else do
  rblinfo.0=1
  rblinfo.1='COMMIT-INFO PARENTS 0'
 end
 rc=0
 return 'OK'
""")
rc, output = run(list_source)
assert rc == 0 and output == ["COUNT 2", "OID " + C2, "OID " + TIP], output

# Strict sidecar reader accepts only the complete framed state.
reader = READER.replace("'STATE GITREB REPO' objectfm", "rrsstate=0")
reader = reader.replace("rrsstate=rc", "rrsstate=0")
reader = reader.replace("drop rrs.\n", "")
reader = reader.replace("'EXECIO * DISKR GITREB REPO' objectfm '1 (STEM RRS. FINIS'",
                        "rc=0")
valid_lines = [
    "REBASE1", "BRANCH main", "ORIGINAL " + TIP, "UPSTREAM " + UPSTREAM,
    "BASE " + BASE, "COUNT 2", "COMMIT 1 " + C2, "COMMIT 2 " + TIP, "END 2",
]
driver = "\n".join(f"rrs.{i}='{line}'" for i, line in enumerate(valid_lines, 1))
driver += f"\nrrs.0={len(valid_lines)}\ncall readrebasestate\nsay 'RC' result\n"
driver += "say 'BRANCH' rebranch\nsay 'COUNT' recount\nexit 0\n"
reader += "validref:\n return 'OK'\n"
rc, output = run(driver + reader)
assert rc == 0 and output == ["RC OK", "BRANCH main", "COUNT 2"], output
bad = valid_lines[:-1] + ["END 3"]
bad_driver = "\n".join(f"rrs.{i}='{line}'" for i, line in enumerate(bad, 1))
bad_driver += f"\nrrs.0={len(bad)}\ncall readrebasestate\nsay result\nexit 0\n"
rc, output = run(bad_driver + reader)
assert rc == 0 and output == ["ERROR"], output

# Public orchestration with every CMS command replaced by a deterministic stub.
router = BLOCK
router = re.sub(
    r"'PIPE CMS EXEC GITWT --FM' objectfm 'REBASE-STATE \| STEM REBSTATEOUT\.'",
    "call stateout\n    rc=0", router)
router = re.sub(
    r"'PIPE CMS EXEC GITVREF --FM' objectfm 'HEAD \| STEM REBHEADOUT\.'",
    "rebheadout.0=1\n   rebheadout.1='refs/heads/main'\n   rc=0", router)
router = router.replace(
    "'EXEC GITWT --FM' objectfm 'CHECK-REBASE' rebbranch reboriginal",
    "say 'CHECK'")
router = re.sub(r"'PIPE CMS' rebmbcmd '\| STEM REBMBOUT\.'",
                "rebmbout.0=1\n   rebmbout.1='MERGE-BASE " + BASE + "'\n   rc=0",
                router)
router = router.replace("'MAKEBUF'", "rebbuf=0").replace("'DROPBUF' rebbuf", "rc=0")
router = re.sub(
    r"'PIPE CMS EXEC GITWT --FM' objectfm,\n\s*'REBASE-INIT-STACK \| STEM REBINITOUT\.'",
    "call captureinit\n    rebinitrc=0", router)
router = router.replace(
    "'EXEC GIT --FM' objectfm 'CHERRY-PICK' rblist.rebi,\n"
    "         '-m' 'Rebase_'||rblist.rebi",
    "call replayone rblist.rebi")
router = router.replace("'EXEC GIT --FM' objectfm 'RESET --hard' rebupstream",
                        "call resetupstream")
router = router.replace("'EXEC GIT --FM' objectfm 'RESET --hard' reboriginal",
                        "call resetoriginal")
router = router.replace("'EXEC GITWT --FM' objectfm 'REBASE-CLEAR'",
                        "call clearstate")
router = re.sub(
    r"'EXEC GITUPD --FM' objectfm 'PULL-HEAD' rebbranch,\n\s*reboriginal rebupstream",
    "say 'FF' rebbranch reboriginal rebupstream", router)
driver = ("parse arg cli_rest\nrest=cli_rest\ncommand='REBASE'\nobjectfm='B'\n"
          "scenario='DIVERGED'\nstatepresent=0\nfailpick=0\nfailreset=0\n"
          "failresetupstream=0\npickcalls=0\n")
stubs = f"""
resolveancestor:
 return '{UPSTREAM}'
validbranch:
 return 'OK'
localbranchtip:
 return '{TIP}'
mergeancestor:
 parse arg maa,mad
 if scenario='UP_TO_DATE' then return 'YES'
 if scenario='FAST_FORWARD' & maa='{TIP}' then return 'YES'
 return 'NO'
rebaselist:
 rblist.1='{C2}'
 rblist.2='{TIP}'
 return 2
stateout:
 rebstateout.0=1
 if statepresent=0 then rebstateout.1='REBASE STATE ABSENT'
 else do
  rebstateout.1='REBASE STATE PRESENT'
  rebstateout.0=3
  rebstateout.2='REBASE BRANCH main'
  rebstateout.3='REBASE ORIGINAL {TIP}'
 end
 return 'OK'
captureinit:
 do queued()
  parse pull qline
  say 'QUEUE' qline
 end
 return 'OK'
replayone:
 parse arg picked
 pickcalls=pickcalls+1
 say 'PICK' picked
 if failpick=pickcalls then rc=8
 else rc=0
 return 'OK'
resetupstream:
 say 'RESET-UPSTREAM' rebupstream
 if failresetupstream=1 then rc=8
 else rc=0
 return 'OK'
resetoriginal:
 say 'RESET' reboriginal
 if failreset=1 then rc=8
 else rc=0
 return 'OK'
clearstate:
 say 'CLEAR'
 rc=0
 return 'OK'
"""
router_source = driver + router + "exit 0\n" + stubs


def run_scenario(name, *, args=("upstream",)):
    source = router_source.replace("scenario='DIVERGED'", f"scenario='{name}'")
    return run(source, args)


rc, output = run_scenario("UP_TO_DATE")
assert rc == 0 and output == ["CHECK", "Already up to date " + TIP], output
rc, output = run_scenario("FAST_FORWARD")
assert rc == 0 and output == ["CHECK", "FF main " + TIP + " " + UPSTREAM,
                              "REBASE FAST-FORWARD main " + TIP + " " + UPSTREAM], output
rc, output = run_scenario("DIVERGED")
assert rc == 0, output
assert output[:8] == [
    "CHECK", "QUEUE main", "QUEUE " + TIP, "QUEUE " + UPSTREAM,
    "QUEUE " + BASE, "QUEUE 2", "QUEUE " + C2, "QUEUE " + TIP,
], output
assert output[8:] == [
    "RESET-UPSTREAM " + UPSTREAM,
    "PICK " + C2, "PICK " + TIP, "CLEAR",
    "REBASE COMPLETE main " + TIP + " " + UPSTREAM + " 2",
], output

failed = router_source.replace("failpick=0", "failpick=2")
rc, output = run(failed, ["upstream"])
assert rc == 8 and output[-3:] == ["PICK " + TIP, "RESET " + TIP, "CLEAR"], output
failed_reset = router_source.replace("failpick=0", "failpick=1").replace(
    "failreset=0", "failreset=1")
rc, output = run(failed_reset, ["upstream"])
assert rc == 8 and output[-3:] == [
    "PICK " + C2, "RESET " + TIP,
    "GIT REBASE: replay failed; rollback failed so rebase state was retained",
] and "CLEAR" not in output, output

aborting = router_source.replace("statepresent=0", "statepresent=1", 1)
rc, output = run(aborting, ["--abort"])
assert rc == 0 and output == ["RESET " + TIP, "CLEAR", "REBASE ABORTED main " + TIP], output
existing = router_source.replace("statepresent=0", "statepresent=1", 1)
rc, output = run(existing, ["upstream"])
assert rc == 8 and output == ["GIT REBASE: a rebase is already in progress"], output

print("REBASE HOST TESTS PASS 9")
