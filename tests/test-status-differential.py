#!/usr/bin/env python3
"""Compare extracted production STATUS logic with reference Git porcelain v1."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WT = (ROOT / "src" / "GITWT.EXEC").read_text()
START = "if command='STATUS' then do"
END = "if command='DIFF' then do"
BLOCK = WT[WT.index(START):WT.index(END, WT.index(START))]
assert "if x\\=' ' | y\\=' ' then say x||y||' '||p" in BLOCK


def git(repo, *args, input=None):
    return subprocess.run(["git", *args], cwd=repo, input=input, check=True,
                          capture_output=True).stdout


def tree_map(repo):
    result = {}
    for record in git(repo, "ls-tree", "-r", "-z", "HEAD").split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        _mode, _kind, oid = meta.split()
        result[path.decode()] = oid.decode().upper()
    return result


def index_map(repo):
    result = {}
    for record in git(repo, "ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        _mode, oid, _stage = meta.split()
        result[path.decode()] = oid.decode().upper()
    return result


def run_status(repo, paths, args):
    base = tree_map(repo)
    index = index_map(repo)
    lines = ["parse arg rest", "command='STATUS'", "objectfm='B'",
             f"mapcount={len(paths)}"]
    for number, path in enumerate(paths, 1):
        fn = f"F{number}"
        pathhex = path.encode().hex().upper()
        workfile = repo / path
        workoid = (git(repo, "hash-object", "--no-filters", "--", path)
                   .decode().strip().upper() if workfile.exists() else "0" * 40)
        lines += [
            f"mapfn.{number}='{fn}'", f"mapft.{number}='DATA'",
            f"mapfm.{number}='B'", f"maplf.{number}=1",
            f"mapbase.{number}='{base.get(path, '0' * 40)}'",
            f"mapstage.{number}='{index.get(path, '0' * 40)}'",
            f"mappath.{number}='{pathhex}'",
            f"exists.{fn}={1 if workfile.exists() else 0}",
            f"workhash.{fn}='{workoid}'",
        ]
    block = BLOCK.replace("call loadmap", "result='OK'")
    block = block.replace("call readmergestate", "result='ABSENT'")
    block = block.replace("'STATE' mapfn.i mapft.i mapfm.i",
                          "call statework mapfn.i")
    block = block.replace("call workoid mapfn.i,mapft.i,mapfm.i,maplf.i,0",
                          "call workhashstub mapfn.i")
    source = "\n".join(lines) + "\n" + block + "\nexit 0\n"
    source += "\n" + WT[WT.index("matchliteral:\n"):
              WT.index("scanuntracked:", WT.index("matchliteral:\n"))]
    source += """
toasciihex:
 parse arg text
 return c2x(text)
statework:
 parse arg wofn
 if exists.wofn=1 then rc=0
 else rc=28
 return 'OK'
workhashstub:
 parse arg wofn
 return workhash.wofn
asciitocms:
 parse arg hx
 return x2c(hx)
"""
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "status.rexx"
        path.write_text(source)
        compiled = subprocess.run(["rexx", "-c", str(path), "/dev/null"],
                                  capture_output=True)
        if compiled.returncode != 0:
            raise RuntimeError(compiled.stderr.decode() + compiled.stdout.decode())
        result = subprocess.run(["rexx", str(path), *args],
                                capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(result.stdout + result.stderr)
    return result.stdout


with tempfile.TemporaryDirectory() as td:
    repo = Path(td) / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Status Test")
    git(repo, "config", "user.email", "status@example.invalid")
    for path in ("clean", "staged", "modified", "both", "gone", "stagedgone"):
        (repo / path).write_text("base\n")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "base")

    (repo / "staged").write_text("staged\n")
    git(repo, "add", "staged")
    (repo / "modified").write_text("modified\n")
    (repo / "both").write_text("staged\n")
    git(repo, "add", "both")
    (repo / "both").write_text("both\n")
    (repo / "gone").unlink()
    (repo / "stagedgone").unlink()
    git(repo, "add", "-u", "stagedgone")
    (repo / "added").write_text("added\n")
    git(repo, "add", "added")
    (repo / "addgone").write_text("addgone\n")
    git(repo, "add", "addgone")
    (repo / "addgone").unlink()

    paths = sorted(set(tree_map(repo)) | set(index_map(repo)))
    expected = git(repo, "status", "--porcelain=v1", "--untracked-files=no",
                   "--no-renames").decode()
    assert run_status(repo, paths, ["--short"]) == expected
    assert run_status(repo, paths, ["--porcelain"]) == expected

    selected = ["added", "both"]
    selected_expected = git(
        repo, "status", "--porcelain=v1", "--untracked-files=no",
        "--no-renames", "--", *selected).decode()
    assert run_status(repo, paths, ["--short", "--", *selected]) == selected_expected

    # A clean tree emits no records in the compact forms.
    git(repo, "reset", "--hard", "-q", "HEAD")
    git(repo, "clean", "-fdq")
    assert run_status(repo, paths, ["--short"]) == ""

print("STATUS DIFFERENTIAL HOST PASS 4")
