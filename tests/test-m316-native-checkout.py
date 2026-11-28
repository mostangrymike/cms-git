#!/usr/bin/env python3
"""Host regression for M316 native first checkout."""
from pathlib import Path
import hashlib
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd=None, env=None, binary=False):
    return subprocess.run(args, cwd=cwd, env=env, check=True,
                          capture_output=True, text=not binary)


with tempfile.TemporaryDirectory() as td:
    base = Path(td)
    repo = base / "repo"
    repo.mkdir()
    run("git", "init", "-q", cwd=repo)
    run("git", "config", "user.name", "M316 Test", cwd=repo)
    run("git", "config", "user.email", "m316@example.invalid", cwd=repo)
    files = {
        "README.md": b"hello\n",
        "a/same.txt": b"first\n",
        "b/same.txt": b"second\n",
        "src/GIT.EXEC": b"say 'not the runtime'\n",
        "wide.txt": b"x" * 500 + b"\n",
        "utf8.txt": "snowman: \u2603\n".encode(),
        "binary.bin": b"\x00\x01\xff\x80\n",
        "spaces.txt": b"trailing   \n",
    }
    for name, data in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    run("git", "add", ".", cwd=repo)
    run("git", "commit", "-q", "-m", "fixture", cwd=repo)
    tree = run("git", "rev-parse", "HEAD^{tree}", cwd=repo).stdout.strip()

    work = base / "work"
    work.mkdir()
    objects = run("git", "rev-list", "--objects", "HEAD", cwd=repo).stdout
    for line in objects.splitlines():
        oid = line.split()[0].upper()
        typ = run("git", "cat-file", "-t", oid, cwd=repo).stdout.strip().upper()
        body = run("git", "cat-file", typ.lower(), oid, cwd=repo,
                   binary=True).stdout
        records = [f"OID {oid}", f"TYPE {typ}", f"SIZE {len(body)}"]
        hx = body.hex().upper()
        records += ["DATA " + hx[i:i + 64] for i in range(0, len(hx), 64)]
        (work / f"{oid[:8]}.GITOBJ.B").write_text("\n".join(records) + "\n")

    exe = base / "gitwchk"
    subprocess.run(
        ["gcc", "-x", "c", "-std=c89", "-Wall", "-Wextra", "-Werror",
         "-DGITWCHK_HOST", *os.environ.get("CFLAGS", "").split(),
         str(ROOT / "src" / "GITWCHK.C"),
         "-o", str(exe)], check=True,
    )
    env = os.environ.copy()
    env["GITWCHK_HOST_DIR"] = str(work)
    result = subprocess.run([str(exe), tree, "B", "B"], cwd=work, env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"CHECKED OUT TREE FILES {len(files)}" in result.stdout

    maplines = (work / "GITWORK.REPO.B").read_text().splitlines() if (work / "GITWORK.REPO.B").exists() else []
    assert maplines, (result.stdout, result.stderr, list(work.iterdir()))
    assert maplines[0] == f"WORK1 {len(files)}"
    entries = {}
    for i, line in enumerate(maplines):
        if line.startswith("ENTRY "):
            _, num, fn, ft, fm, lf = line.split()
            pathhex = maplines[i + 3].split()[2]
            path = bytes.fromhex(pathhex).decode()
            entries[path] = (fn, ft, fm, int(lf))
    assert set(entries) == set(files), (result.stdout, set(entries), set(files))
    assert not (work / "GIT.EXEC.B").exists()
    assert entries["src/GIT.EXEC"][0].startswith("WT")
    assert entries["a/same.txt"][0] != entries["b/same.txt"][0]

    ebcdic_to_ascii = {}
    table = [
        0x40,0x5A,0x7F,0x7B,0x5B,0x6C,0x50,0x7D,0x4D,0x5D,0x5C,0x4E,0x6B,0x60,0x4B,0x61,
        0xF0,0xF1,0xF2,0xF3,0xF4,0xF5,0xF6,0xF7,0xF8,0xF9,0x7A,0x5E,0x4C,0x7E,0x6E,0x6F,
        0x7C,0xC1,0xC2,0xC3,0xC4,0xC5,0xC6,0xC7,0xC8,0xC9,0xD1,0xD2,0xD3,0xD4,0xD5,0xD6,
        0xD7,0xD8,0xD9,0xE2,0xE3,0xE4,0xE5,0xE6,0xE7,0xE8,0xE9,0xAD,0xE0,0xBD,0x5F,0x6D,
        0x79,0x81,0x82,0x83,0x84,0x85,0x86,0x87,0x88,0x89,0x91,0x92,0x93,0x94,0x95,0x96,
        0x97,0x98,0x99,0xA2,0xA3,0xA4,0xA5,0xA6,0xA7,0xA8,0xA9,0xC0,0x4F,0xD0,0xA1,
    ]
    for ascii_value, ebcdic_value in zip(range(32, 127), table):
        ebcdic_to_ascii[ebcdic_value] = ascii_value
    ebcdic_to_ascii[0x05] = 9

    for path, (fn, ft, fm, lf) in entries.items():
        records = (work / f"{fn}.{ft}.{fm}").read_bytes().splitlines()
        if records and records[0][:1] in (b"\0", b"\1"):
            lines = []
            current = bytearray()
            for record in records:
                flag, data = record[0], record[1:]
                if flag == 0 and current:
                    lines.append(bytes(current))
                    current.clear()
                current += data
            if current:
                lines.append(bytes(current))
            rebuilt = b"\n".join(lines)
        else:
            rebuilt = b"\n".join(
                bytes(ebcdic_to_ascii[b] for b in record) for record in records
            )
        if lf:
            rebuilt += b"\n"
        expected = run("git", "show", f"HEAD:{path}", cwd=repo,
                       binary=True).stdout
        assert rebuilt == expected, path

print("M316 NATIVE CHECKOUT HOST PASS")
