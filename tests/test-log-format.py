#!/usr/bin/env python3
"""Execute the bounded loose-store LOG format routines on the host."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VREF = (ROOT / "src" / "GITVREF.EXEC").read_text()
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
for token in ("if command = 'SHALLOW-SET' then do",
              "if command = 'SHALLOW-LIST' then do",
              "ns.15='GITSHAL REPO'", "do nsi=1 to 15"):
    assert token in GIT, token


def section(start, end):
    begin = VREF.index(start)
    finish = VREF.index(end, begin)
    return VREF[begin:finish]


TRAVERSAL = section("tryloosefmt:\n", "/* Render bounded commit lanes")
GRAPH = section("emitfmtgraph:\n", "trylooselog:\n")
PARSE = section("parsecommit:\n", "/* Emit the COMMIT metadata")
DIRECT = section("directinput:\n", "readparents:\n")
for fmt in ("LOGONELINE", "LOGGRAPH", "LOGBOTH"):
    assert f"c='{fmt}'" in DIRECT, fmt
assert "pc_val=x2d(pc_byte)" in PARSE
assert "pc_byte>='20'" not in PARSE
PROBE = (" 'SET CMSTYPE HT'\n 'STATE' lf_probe 'GITOBJ' lf_fm\n"
         " lf_rc=rc\n 'SET CMSTYPE RT'\n")
assert PROBE in TRAVERSAL
TRAVERSAL = TRAVERSAL.replace(PROBE, " lf_rc=0\n")
for line in (TRAVERSAL + GRAPH + PARSE).splitlines():
    assert len(line) <= 80, line

STUBS = """
objectdisk:
 return 'B'
readllcold:
 return 'ERROR'
readllobj:
 if left(obj.ll_id,4)='OBJ.' then do
   call shallowmarked
  if result='YES' then return 'SHALLOW'
  if result='NO' then return 'UNMARKED'
  if result='ABSENT' then return 'MISSING'
  return 'ERROR'
 end
 rlo_type='COMMIT'
 rlo_hex=obj.ll_id
 rlo_size=size.ll_id
 call parsecommit
 return result
shallowmarked:
 if shallowmode='YES' & shallowoid=ll_id then return 'YES'
 if shallowmode='NO' then return 'NO'
 if shallowmode='ERROR' then return 'ERROR'
 return 'ABSENT'
verifylltree:
 return 'OK'
emitverified:
 return 'OK'
asciitocms:
 parse arg ah
 if ah='' then return ''
 if length(ah)//2\\=0 then return 'ERROR'
 return x2c(ah)
"""

TREE = "11" * 20


def commit(parents, subject):
    header = b"tree " + TREE.encode() + b"\n"
    for parent in parents:
        header += b"parent " + parent.encode() + b"\n"
    raw = header + b"\n" + subject
    return raw


def run(start, objects, depth, *, graph=False, oneline=False, packed=(),
        shallow_mode='ABSENT', shallow_oid=''):
    lines = [
        "parse arg .",
        f"oid='{start}'",
        f"depth={depth}",
        f"loggraph={1 if graph else 0}",
        f"logoneline={1 if oneline else 0}",
        f"shallowmode='{shallow_mode}'",
        f"shallowoid='{shallow_oid}'",
    ]
    for index, (oid, raw) in enumerate(objects.items(), 1):
        lines.append(f"id{index}='{oid}'")
        lines.append(f"obj.id{index}='{raw.hex().upper()}'")
        lines.append(f"size.id{index}={len(raw)}")
    for index, oid in enumerate(packed, 1):
        lines.append(f"pid{index}='{oid}'")
        lines.append(f"packed.pid{index}=1")
    lines += [
        "call tryloosefmt",
        "say 'RC' result",
        "if result='ERROR' then exit 8",
        "exit 0",
        TRAVERSAL,
        GRAPH,
        PARSE,
        STUBS,
    ]
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "logfmt.rexx"
        path.write_text("\n".join(lines) + "\n")
        subprocess.run(["rexx", "-c", str(path), "/dev/null"], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result = subprocess.run(["rexx", str(path)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    return result.returncode, result.stdout.splitlines()


def expect(run_result, records):
    rc, actual = run_result
    assert rc == 0, (rc, actual)
    assert actual == records, (actual, records)


root = "AA" * 20
child = "BB" * 20
merge = "CC" * 20
left = "DD" * 20
right = "EE" * 20
objects = {
    root: commit([], b"root subject\n"),
    child: commit([root], b"child subject\n\nbody\n"),
    left: commit([root], b"left subject\n"),
    right: commit([root], b"right subject\n"),
    merge: commit([left, right], b"merge subject\n"),
}

expect(run(child, objects, 0, oneline=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    "LOG ONELINE BEGIN",
    f"LOG ONELINE {child[:8]} child subject",
    "LOG ONELINE NODES 1",
    "LOG ONELINE END",
    "RC OK",
])
expect(run(child, objects, 1, oneline=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    "LOG ONELINE BEGIN",
    f"LOG ONELINE {child[:8]} child subject",
    f"LOG ONELINE {root[:8]} root subject",
    "LOG ONELINE NODES 2",
    "LOG ONELINE END",
    "RC OK",
])
expect(run(merge, objects, 3, graph=True, oneline=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    "LOG GRAPH BEGIN",
    f"* {merge[:8]} merge subject",
    f"*| {left[:8]} left subject",
    f"|* {right[:8]} right subject",
    f"* {root[:8]} root subject",
    "LOG GRAPH NODES 4",
    "LOG GRAPH END",
    "RC OK",
])
expect(run(merge, objects, 2, graph=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    "LOG GRAPH BEGIN",
    f"* {merge} merge subject",
    f"*| {left} left subject",
    f"|* {right} right subject",
    "LOG GRAPH NODES 3",
    "LOG GRAPH END",
    "RC OK",
])

duplicate = "FF" * 20
dup_objects = {
    root: objects[root],
    duplicate: commit([root, root], b"duplicate parent\n"),
}
expect(run(duplicate, dup_objects, 1, graph=True, oneline=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    "LOG GRAPH BEGIN",
    f"* {duplicate[:8]} duplicate parent",
    f"* {root[:8]} root subject",
    "LOG GRAPH NODES 2",
    "LOG GRAPH END",
    "RC OK",
])

assert "shallowmarked:" in VREF
assert "STATE GITSHAL REPO" in VREF
assert "LOG MISSING PARENT NOT MARKED SHALLOW" in VREF
missing = "12" * 20
shallow_objects = {child: commit([missing], b"shallow child\n")}
expect(run(child, shallow_objects, 5, oneline=True,
           shallow_mode='YES', shallow_oid=missing), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    f"LOG SHALLOW BOUNDARY {missing}",
    "LOG ONELINE BEGIN",
    f"LOG ONELINE {child[:8]} shallow child",
    "LOG ONELINE NODES 1",
    "LOG ONELINE END",
    "RC OK",
])
rc, output = run(child, shallow_objects, 5, oneline=True, shallow_mode='NO')
assert rc == 8, output
assert "LOG MISSING PARENT NOT MARKED SHALLOW " + missing in output, output
expect(run(child, shallow_objects, 5, oneline=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    f"LOG SHALLOW BOUNDARY {child}",
    "LOG ONELINE BEGIN",
    f"LOG ONELINE {child[:8]} shallow child",
    "LOG ONELINE NODES 1",
    "LOG ONELINE END",
    "RC OK",
])
# A packed object that the cold path cannot read must still fail closed
# when the shallow sidecar exists, never truncate silently.
rc, output = run(child, shallow_objects, 5, oneline=True, packed=(missing,),
                 shallow_mode='NO')
assert rc == 8, output
assert "LOG MISSING PARENT NOT MARKED SHALLOW " + missing in output, output

# LOG must read packed ancestors through the cold path before deciding a
# loose miss is the shallow boundary.
readll = section("readllobj:\n", "/* Read one packed object through")
assert readll.index("call readllcold") < readll.index("call llmissing")
assert "'PACK-READ' ll_id" in section("readllcold:\n", "/* Extract tree")
assert "'PACK-VERIFY' ll_id" in section("verifyllcold:\n", "/* Parse one raw tree")

control = "23" * 20
long_subject = "34" * 20
control_objects = {
    control: commit([], b"hello\x01world\n"),
    long_subject: commit([], b"x" * 100 + b"\n"),
}
expect(run(control, control_objects, 0, oneline=True), [
    "LOG LOOSE SNAPSHOTS VERIFIED",
    "LOG ONELINE BEGIN",
    f"LOG ONELINE {control[:8]} hello?world",
    "LOG ONELINE NODES 1",
    "LOG ONELINE END",
    "RC OK",
])
rc, output = run(long_subject, control_objects, 0, graph=True)
assert rc == 0
line = next(line for line in output if line.startswith("* "))
assert len(line) <= 80
assert line == "* " + long_subject + " " + "x" * (80 - 43)

parents = [f"{i:040X}" for i in range(1, 66)]
too_many = "45" * 20
bad_objects = {too_many: commit(parents, b"too many parents\n")}
rc, output = run(too_many, bad_objects, 0, oneline=True)
assert rc == 8
assert output == ["RC ERROR"]

print("LOG FORMAT HOST TESTS PASS 10")
