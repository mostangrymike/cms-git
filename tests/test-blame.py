#!/usr/bin/env python3
"""Host tests for bounded first-parent BLAME provenance."""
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


BLOCK = section(WT, "if command='BLAME' then do",
                "/* Compare two verified commits")
LCS = section(WT, "lcsmatches:\n", "buildconflictmarkers:\n")
BODY = section(WT, "bodyrecords:\n", "blobrecords:\n")
VALID = section(WT, "validtext:\n", "bytepos:\n")
ROUTER = section(GIT, "if command = 'BLAME' then do", "if command = 'RESET' then do")
for token in ("bl_totalcells+bl_cells>262144", "bl_step=1 to 64",
              "blame does not follow merge commits", "BLAME SHALLOW BOUNDARY",
              "bl_finalprov.bl_dest=bl_prov.bl_i",
              "blame cannot read ancestor path"):
    assert token in BLOCK, token
for source in (BLOCK, LCS, BODY, VALID, ROUTER):
    for line in source.splitlines():
        assert len(line) <= 80, line

C1 = "01" * 20
C2 = "02" * 20
C3 = "03" * 20
PATHHEX = b"file.txt".hex().upper()


def q(value):
    return "'" + value.replace("'", "''") + "'"


def body(lines):
    return ("\n".join(lines) + "\n").encode("ascii").hex().upper()


def run_backend(states, parents, start=C3):
    path_stub = ["pathstatefor:", " parse arg pscommit,pspath",
                 " blstateoid=''", " blstatebody=''"]
    for commit, value in states.items():
        if value is None:
            path_stub += [f" if pscommit='{commit}' then return 'ABSENT'"]
        elif value == "ERROR":
            path_stub += [f" if pscommit='{commit}' then return 'ERROR'"]
        else:
            oid, raw = value
            path_stub += [f" if pscommit='{commit}' then do",
                          f"  blstateoid='{oid}'",
                          f"  blstatebody='{raw}'",
                          "  return 'OK'", " end"]
    path_stub += [" return 'ERROR'"]
    info_stub = ["commitinfostub:", " parse arg cicur"]
    for commit, plist in parents.items():
        info_stub += [f" if cicur='{commit}' then do",
                      f"  bl_ci.0={len(plist) + 1}",
                      f"  bl_ci.1='COMMIT-INFO PARENTS {len(plist)}'"]
        for index, parent in enumerate(plist, 2):
            info_stub += [f"  bl_ci.{index}='COMMIT-INFO PARENT {parent}'"]
        info_stub += ["  return 'OK'", " end"]
    info_stub += [" return 'ERROR'"]
    source = BLOCK.replace("'PIPE CMS' bl_cicmd '| STEM BL_CI.'",
                           "call commitinfostub bl_current\n      rc=0")
    source = (f"parse arg rest\ncommand='BLAME'\nobjectfm='B'\n"
              f"rest='{start} file.txt'\n" + source + "exit 0\n" +
              "\n".join(path_stub + info_stub) + "\n" +
              "rootfor:\n parse arg rf\n if rf='" + C2 + "' then return 'ERROR'\n"
              " return 'ROOT'\n"
              "toasciihex:\n parse arg tx\n return c2x(tx)\n"
              "asciitocms:\n parse arg hx\n return x2c(hx)\n" +
              LCS + BODY + VALID)
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "blame.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    return result.returncode, result.stdout.splitlines()


b1 = "10" * 20
b2 = "20" * 20
b3 = "30" * 20
states = {
    C1: (b1, body(["alpha", "root", "omega"])),
    C2: (b2, body(["alpha", "changed", "omega"])),
    C3: (b3, body(["alpha", "changed", "inserted", "omega"])),
}
parents = {C1: [], C2: [C1], C3: [C2]}
rc, output = run_backend(states, parents)
assert rc == 0, output
assert output == [
    "BLAME BEGIN " + C3 + " file.txt",
    "BLAME LINE 1 " + C1 + " alpha",
    "BLAME LINE 2 " + C2 + " changed",
    "BLAME LINE 3 " + C3 + " inserted",
    "BLAME LINE 4 " + C1 + " omega",
    "BLAME COUNT 4",
    "BLAME END",
], output

same = "40" * 20
same_states = {commit: (same, states[C1][1]) for commit in (C1, C2, C3)}
rc, output = run_backend(same_states, parents)
assert rc == 0, output
assert all(line.split()[3] == C1 for line in output if line.startswith("BLAME LINE")), output

introduced = dict(states)
introduced[C2] = None
rc, output = run_backend(introduced, parents)
assert rc == 0, output
assert all(line.split()[3] == C3 for line in output if line.startswith("BLAME LINE")), output

shallow = dict(states)
shallow[C2] = "ERROR"
rc, output = run_backend(shallow, parents)
assert rc == 0, output
assert output[1] == "BLAME SHALLOW BOUNDARY " + C3, output
assert all(line.split()[3] == C3 for line in output if line.startswith("BLAME LINE")), output

merge_parents = {C3: [C2, C1]}
rc, output = run_backend(states, merge_parents)
assert rc == 8 and output == ["GITWT: blame does not follow merge commits " + C3], output

binary_states = dict(states)
binary_states[C3] = (b3, b"alpha\x00omega\n".hex().upper())
rc, output = run_backend(binary_states, parents)
assert rc == 8 and output == ["GITWT: blame supports at most 2048 CMS text lines"], output

large1 = body([f"line {i}" for i in range(300)])
large2 = body([f"line {i}" for i in range(1, 301)])
large_states = {C1: (b1, large1), C2: (b2, large2), C3: (b3, large2)}
rc, output = run_backend(large_states, parents)
assert rc == 8 and output == ["GITWT: blame history exceeds the LCS limit"], output

router = ROUTER.replace(
    "address command 'EXEC GITWT --FM' objectfm 'BLAME' bloid blpath",
    "say 'BLAME' bloid blpath")
router = "parse arg rest\ncommand='BLAME'\nobjectfm='B'\n" + router
router += f"""
resolveancestor:
 parse arg spec
 if spec='HEAD' | spec='rev' then return '{C3}'
 return 'ERROR'
"""


def run_router(args):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "blame-router.rexx"
        path.write_text(router)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
    return result.returncode, result.stdout.splitlines()


for args in (["file.txt"], ["--", "file.txt"], ["rev", "file.txt"],
             ["rev", "--", "file.txt"]):
    rc, output = run_router(args)
    assert rc == 0 and output == ["BLAME " + C3 + " file.txt"], (args, output)
rc, output = run_router(["missing", "file.txt"])
assert rc == 8 and output == ["GIT: cannot resolve blame revision missing"], output

# Packed-object tolerance guards
wt = Path("src/GITWT.EXEC").read_text()
assert "parse arg readid, fullflag" in wt
assert "call readloose restoreoid,'FULL'" in wt
assert "if readtype\\='BLOB' then return 'ERROR'" in wt
assert "ctvok=0" in wt and "ctverifyout.ctvi" in wt
vr = Path("src/GITVREF.EXEC").read_text()
assert "resolveverify.rvi" in vr
assert "ll_vout.ll_vi2" in vr
gx = Path("src/GIT.EXEC").read_text()
assert "fsverify.fsvi" in gx

print("BLAME HOST TESTS PASS 10")
