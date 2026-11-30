#!/usr/bin/env python3
"""Host regression for M315 direct PACK-to-loose-object import."""
from pathlib import Path
import hashlib
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIN_SRC = (ROOT / "src" / "GITFIN.C").read_text()
for token in ("struct idxent", "cat_object", "FAST INDEX PASS",
              "M175 PACK CAT PASS", "IDX1 "):
    assert token in FIN_SRC, token


def run(*args, cwd=None, env=None):
    return subprocess.run(args, cwd=cwd, env=env, check=True,
                          capture_output=True, text=True)


with tempfile.TemporaryDirectory() as td:
    base = Path(td)
    repo = base / "repo"
    repo.mkdir()
    run("git", "init", "-q", cwd=repo)
    run("git", "config", "user.name", "M315 Test", cwd=repo)
    run("git", "config", "user.email", "m315@example.invalid", cwd=repo)
    (repo / "file.txt").write_text("first\n")
    run("git", "add", "file.txt", cwd=repo)
    run("git", "commit", "-q", "-m", "first", cwd=repo)
    (repo / "file.txt").write_text("second\n" + "x" * 200 + "\n")
    run("git", "add", "file.txt", cwd=repo)
    run("git", "commit", "-q", "-m", "second", cwd=repo)
    for number in range(3, 12):
        (repo / "file.txt").write_text(
            "second\n" + "x" * 200 + "y" * number + "\n")
        run("git", "add", "file.txt", cwd=repo)
        run("git", "commit", "-q", "-m", f"delta {number}", cwd=repo)

    revs = run("git", "rev-list", "--objects", "HEAD", cwd=repo).stdout
    oids = [line.split()[0] for line in revs.splitlines()]
    pack = subprocess.run(
        ["git", "pack-objects", "--stdout", "--delta-base-offset"],
        cwd=repo, input=("\n".join(oids) + "\n").encode(), check=True,
        capture_output=True,
    ).stdout
    assert pack[:4] == b"PACK"
    count = int.from_bytes(pack[8:12], "big")
    assert count == len(set(oids))

    work = base / "work"
    work.mkdir()
    hexed = pack.hex().upper()
    (work / "dd:PACKIN").write_text(
        "\n".join(hexed[i:i + 128] for i in range(0, len(hexed), 128)) + "\n"
    )
    exe = base / "gitfin"
    subprocess.run(
        ["gcc", "-x", "c", "-std=c89", "-Wall", "-Wextra", "-Werror",
         "-DM172_CAPI_ONLY", "-DGITFIN_HOST",
         str(ROOT / "src" / "GITFIN.C"),
         str(ROOT / "tests" / "native_stage_host.c"), "-lz", "-o", str(exe)],
        check=True,
    )
    env = os.environ.copy()
    env["GITFIN_HOST_DIR"] = str(work)
    first = subprocess.run([str(exe), "IMPORT", "B"], cwd=work, env=env,
                           capture_output=True, text=True)
    assert first.returncode == 0, first.stdout + first.stderr
    assert f"FAST IMPORT PASS INSTALLED {count} ALREADY 0" in first.stdout
    loose = list(work.glob("*.GITOBJ.B"))
    assert len(loose) == count

    for path in loose:
        lines = path.read_text().splitlines()
        assert lines[0].startswith("OID ")
        oid = lines[0].split()[1]
        typ = lines[1].split()[1]
        size = int(lines[2].split()[1])
        body = bytes.fromhex("".join(line[5:] for line in lines[3:]))
        assert len(body) == size
        got = hashlib.sha1(
            f"{typ.lower()} {size}".encode() + b"\0" + body
        ).hexdigest().upper()
        assert got == oid, (path, typ, size, got, body[:80])

    second = subprocess.run([str(exe), "IMPORT", "B"], cwd=work, env=env,
                            capture_output=True, text=True)
    assert second.returncode == 0, second.stdout + second.stderr
    assert f"FAST IMPORT PASS INSTALLED 0 ALREADY {count}" in second.stdout

    checked = subprocess.run([str(exe), "PACKCHECK", "B"], cwd=work, env=env,
                             capture_output=True, text=True)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert f"FAST PACK CHECK PASS OBJECTS {count}" in checked.stdout

    (work / "dd:OIDIN").write_text(
        "\n".join(sorted({oid.upper()[:8] for oid in oids})) + "\n")
    swept = subprocess.run([str(exe), "SWEEP", "B"], cwd=work, env=env,
                           capture_output=True, text=True)
    assert swept.returncode == 0, swept.stdout + swept.stderr
    assert f"FSCK SWEEP PASS OBJECTS {count}" in swept.stdout

    indexed = subprocess.run([str(exe), "INDEX", "B"], cwd=work, env=env,
                             capture_output=True, text=True)
    assert indexed.returncode == 0, indexed.stdout + indexed.stderr
    entries = [line for line in indexed.stdout.splitlines()
               if line.startswith("IDX ")]
    assert len(entries) == count, (len(entries), count)
    summary = next(line for line in indexed.stdout.splitlines()
                    if line.startswith("FAST INDEX PASS"))
    assert "FAST INDEX PASS OBJECTS" in summary, summary
    (work / "dd:IDXIN").write_text(indexed.stdout)
    delta_entries = [line.split() for line in entries
                     if len(line.split()) == 4 and line.split()[3] != "0"]
    target = (delta_entries[0][1] if delta_entries
              else loose[0].read_text().splitlines()[0].split()[1])
    cold = subprocess.run([str(exe), "CAT", "B", target], cwd=work, env=env,
                          capture_output=True, text=True)
    assert cold.returncode == 0, cold.stdout + cold.stderr
    assert f"PACKOBJ OID {target}" in cold.stdout, cold.stdout
    assert "M175 PACK CAT PASS" in cold.stdout, cold.stdout

    victim = loose[0]
    original = victim.read_text()
    victim.write_text(original.replace("DATA ", "DATA 0", 1))
    corrupt = subprocess.run([str(exe), "SWEEP", "B"], cwd=work, env=env,
                             capture_output=True, text=True)
    assert corrupt.returncode == 8
    assert "FSCK OBJECT FAIL" in corrupt.stdout

    pack_file = work / "dd:PACKIN"
    original_pack = pack_file.read_text()
    pack_file.write_text(original_pack[:-2] + ("0" if original_pack[-2] != "0" else "1")
                         + original_pack[-1:])
    bad_pack = subprocess.run([str(exe), "PACKCHECK", "B"], cwd=work, env=env,
                              capture_output=True, text=True)
    assert bad_pack.returncode == 8
    assert "FAST PACK SHA1 FAIL" in bad_pack.stdout

print(f"M315 DIRECT IMPORT HOST PASS {count}")
