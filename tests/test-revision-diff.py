#!/usr/bin/env python3
"""Host guards for bounded revision DIFF routing, manifests, and statistics."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
WT = (ROOT / "src" / "GITWT.EXEC").read_text()


def section(source, start, end):
    begin = source.index(start)
    finish = source.index(end, begin)
    return source[begin:finish]


ROUTER = section(GIT, "if command = 'DIFF' then do", "if command = 'RESET' then do")
BACKEND = section(WT, "if command='DIFF-REV' then do", "/* M273:")
SORT = section(WT, "sortmanifest:\n", "findpath:\n")
MATCH = section(WT, "matchpath:\n", "scanuntracked:")
LCS = section(WT, "lcsmatches:\n", "buildconflictmarkers:")
RESOLVE = section(GIT, "resolveancestor: procedure", "resolvestart: procedure")

for token in ("call resolveancestor diffrev.1", "call resolveancestor diffrev.2",
              "'DIFF-REV'", "diffmode='STAT'"):
    assert token in ROUTER, token
for token in ("collecttree dr_oldroot,1", "collecttree dr_newroot,1",
              "call sortmanifest", "DIFF SUMMARY", "DIFF BINARY",
              "DIFF TOO LARGE", "dr_union>8192"):
    assert token in BACKEND, token
assert "call loadmap" not in BACKEND
assert "VERIFY-OBJECT" in section(WT, "collecttree:\n", "naturalname:")
assert ("if restoresize>65536 then return 'LIMIT'" in WT or "if readsize>65536 then return 'LIMIT'" in WT)
assert "dbrframed=framed" in WT
for line in (ROUTER + BACKEND + SORT + MATCH + LCS + RESOLVE).splitlines():
    assert len(line) <= 80, line


def q(value):
    return "'" + value.replace("'", "''") + "'"


def run(source, args):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "diff.rexx"
        path.write_text(source)
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)
    return result.returncode, result.stdout.splitlines()


OLDOID = "A1" * 20
NEWOID = "B2" * 20
OLDROOT = "01" * 20
NEWROOT = "02" * 20
ZERO = "00" * 20


def backend(old, new, blobs, mode="STAT", paths=(), limits=()):
    lines = ["parse arg rest", "command='DIFF-REV'",
             f"rest={q(OLDOID + ' ' + NEWOID + ' ' + mode + (' ' + ' '.join(paths) if paths else ''))}",
             f"commitold='{OLDOID}'", f"commitnew='{NEWOID}'",
             f"rootold='{OLDROOT}'", f"rootnew='{NEWROOT}'"]
    for side, manifest in ((1, old), (2, new)):
        lines.append(f"mancount.{side}={len(manifest)}")
        for index, (path, oid, filemode) in enumerate(manifest, 1):
            lines.append(f"manpath.{side}.{index}='{path.hex().upper()}'")
            lines.append(f"manoid.{side}.{index}='{oid}'")
            lines.append(f"manmode.{side}.{index}='{filemode}'")
    blob_stub = ["diffblobtorec:", " parse arg dbid", " drop dbr.",
                 " dbrframed=0"]
    for oid, (records, framed) in blobs.items():
        blob_stub.append(f" if dbid='{oid}' then do")
        blob_stub.append(f"  dbrframed={1 if framed else 0}")
        if oid in limits:
            blob_stub.append("  return 'LIMIT'")
        blob_stub.append(f"  dbr.0={len(records)}")
        for index, record in enumerate(records, 1):
            blob_stub.append(f"  dbr.{index}={q(record)}")
        blob_stub += ["  return 'OK'", " end"]
    blob_stub.append(" return 'ERROR'")
    lines += [
        BACKEND,
        "exit 0",
        "rootfor:",
        " parse arg rfid",
        f" if rfid=commitold then return '{OLDROOT}'",
        f" if rfid=commitnew then return '{NEWROOT}'",
        " return 'ERROR'",
        "collecttree:",
        " parse arg ctroot,ctverify",
        " if ctroot=rootold then side=1",
        " else side=2",
        " ccount=mancount.side",
        " do cti=1 to ccount",
        "  cpath.cti=manpath.side.cti",
        "  coid.cti=manoid.side.cti",
        "  cmode.cti=manmode.side.cti",
        " end",
        " return 'OK'",
        *blob_stub,
        "toasciihex:",
        " parse arg tx",
        " return c2x(tx)",
        "asciitocms:",
        " parse arg hx",
        " return x2c(hx)",
        SORT,
        MATCH,
        LCS,
    ]
    return run("\n".join(lines) + "\n", [])


A = "10" * 20
B = "20" * 20
C = "30" * 20
D = "40" * 20
E = "50" * 20
old = [
    (b"a.txt", A, "100644"),
    (b"dir/b.txt", B, "100755"),
    (b"gone.txt", C, "100644"),
]
new = [
    (b"a.txt", D, "100644"),
    (b"dir/b.txt", B, "100644"),
    (b"new.txt", E, "100644"),
]
blobs = {
    A: (["one", "common"], False),
    B: (["b"], False),
    C: (["gone"], False),
    D: (["one", "changed"], False),
    E: (["new"], False),
}

rc, output = backend(old, new, blobs, "NAME")
assert rc == 0, output
assert output == ["a.txt", "dir/b.txt", "gone.txt", "new.txt"], output

rc, output = backend(old, new, blobs, "CONTENT")
assert rc == 0, output
assert output == [
    f"DIFF CONTENT a.txt {A} {D}",
    "DIFF - 2 common",
    "DIFF + 2 changed",
    "DIFF END a.txt",
    "DIFF MODE dir/b.txt 100755 100644",
    "DIFF END dir/b.txt",
    f"DIFF CONTENT gone.txt {C} {ZERO}",
    "DIFF - 1 gone",
    "DIFF END gone.txt",
    f"DIFF CONTENT new.txt {ZERO} {E}",
    "DIFF + 1 new",
    "DIFF END new.txt",
], output

rc, output = backend(old, new, blobs, "STAT")
assert rc == 0, output
assert output == [
    "DIFF STAT a.txt 1 1 +-",
    "DIFF STAT dir/b.txt 0 0 MODE 100755 100644",
    "DIFF STAT gone.txt 0 1 -",
    "DIFF STAT new.txt 1 0 +",
    "DIFF SUMMARY 4 2 2",
], output

rc, output = backend(old, new, blobs, "NAME", ("dir",))
assert rc == 0 and output == ["dir/b.txt"], output
rc, output = backend(old, new, blobs, "NAME", ("*.txt",))
assert rc == 0 and output == ["a.txt", "dir/b.txt", "gone.txt", "new.txt"], output
rc, output = backend(old, new, blobs, "NAME", ("missing",))
assert rc == 4 and output == ["GITWT: pathspec did not match any tree path missing"], output

binary_old = [(b"bin.dat", A, "100644")]
binary_new = [(b"bin.dat", D, "100644")]
binary_blobs = {A: ([], True), D: ([], True)}
rc, output = backend(binary_old, binary_new, binary_blobs, "STAT")
assert rc == 0 and output == ["DIFF STAT bin.dat BIN", "DIFF SUMMARY 1 0 0"], output
rc, output = backend(binary_old, binary_new, binary_blobs, "CONTENT")
assert rc == 0 and output == [
    f"DIFF CONTENT bin.dat {A} {D}", "DIFF BINARY bin.dat", "DIFF END bin.dat"], output

large_old = [(b"big.dat", A, "100644")]
large_new = [(b"big.dat", D, "100644")]
rc, output = backend(large_old, large_new, blobs, "STAT", limits=(A, D))
assert rc == 0 and output == ["DIFF STAT big.dat TOO LARGE", "DIFF SUMMARY 1 0 0"], output
rc, output = backend(large_old, large_new, blobs, "CONTENT", limits=(A, D))
assert rc == 0 and output == [
    f"DIFF CONTENT big.dat {A} {D}", "DIFF TOO LARGE big.dat"], output

rc, output = backend(old, old, blobs, "STAT")
assert rc == 0 and output == ["DIFF SUMMARY 0 0 0"], output

# Router decisions run the exact public block with revision resolution stubbed.
router_source = ROUTER.replace("'EXEC GITWT --FM' objectfm 'DIFF' rest",
                               "say 'LOCAL' rest")
router_source = router_source.replace("address command diffcmd",
                                      "say 'REVISION' diffcmd")
router_source = "parse arg rest\ncommand='DIFF'\nobjectfm='B'\n" + router_source
router_source += f"""
resolveancestor:
 parse arg rarg
 if rarg='HEAD~1' | rarg='old' then return '{OLDOID}'
 if rarg='HEAD' | rarg='new' then return '{NEWOID}'
 return 'ERROR'
"""
rc, output = run(router_source, ["--stat", "HEAD~1", "HEAD"])
assert rc == 0 and output == [
    "REVISION EXEC GITWT --FM B DIFF-REV " + OLDOID + " " + NEWOID + " STAT"], output
rc, output = run(router_source, ["--name-only", "HEAD~1", "HEAD", "--", "a.txt"])
assert rc == 0 and output == [
    "REVISION EXEC GITWT --FM B DIFF-REV " + OLDOID + " " + NEWOID + " NAME a.txt"], output
rc, output = run(router_source, ["file1", "file2"])
assert rc == 0 and output == ["LOCAL file1 file2"], output
rc, output = run(router_source, ["old", "missing"])
assert rc == 8 and output == ["GIT: cannot resolve diff revision"], output
rc, output = run(router_source, ["--stat", "HEAD~1"])
assert rc == 4 and output[0].startswith("Usage: GIT DIFF"), output

# Exercise HEAD~N parsing and verified parent-frame validation without CMS I/O.
resolve_source = RESOLVE.replace("'PIPE CMS' raccmd '| STEM RAOUT.'",
                                 "call readcommitinfo raoid")
resolve_source = "parse arg spec\nobjectfm='B'\ncall resolveancestor spec\nsay result\nexit 0\n" + resolve_source
resolve_source += f"""
resolvetagtarget:
 parse arg rt
 if rt='HEAD' | rt='main' then return '{OLDOID}'
 return 'ERROR'
readcommitinfo: procedure expose raout. rc
 parse arg rci
 if rci='{OLDOID}' then do
  raout.0=2
  raout.1='COMMIT-INFO PARENTS 1'
  raout.2='COMMIT-INFO PARENT {NEWOID}'
 end
 else do
  raout.0=1
  raout.1='COMMIT-INFO PARENTS 0'
 end
 rc=0
 return 'OK'
"""
for spec, expected in (("HEAD~0", OLDOID), ("HEAD~1", NEWOID),
                       ("HEAD~", NEWOID), ("HEAD~2", "ERROR"),
                       ("HEAD~17", "ERROR"), ("HEAD~x", "ERROR"),
                       ("HEAD~1~2", "ERROR"), ("HEAD^", "ERROR")):
    rc, output = run(resolve_source, [spec])
    assert rc == 0 and output == [expected], (spec, rc, output)

print("REVISION DIFF HOST TESTS PASS 18")
