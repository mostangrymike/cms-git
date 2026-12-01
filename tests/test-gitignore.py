#!/usr/bin/env python3
"""Host guard for narrow GITIGNOR REPO ignore support in STATUS untracked scan."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
WT = (ROOT / "src" / "GITWT.EXEC").read_text()
assert "GITIGNOR REPO" in WT
assert "fnmatch: procedure" in WT
assert "ignskip" in WT
assert "ignisdir" in WT
assert "igdir=0" in WT
assert "strip(igl,'T','/')" in WT
assert "igncmp=igncmp||'.*'" in WT
assert "GITWT: cannot safely enumerate untracked files on" in WT
for line in WT.splitlines():
    assert len(line) <= 80, line
print("GITIGNORE HOST GUARDS PASS 9")
