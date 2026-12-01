#!/usr/bin/env python3
"""Host guard for M321 FETCH remote-list parsing."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

FETCH = GIT[GIT.index("if command='FETCH' then do"):GIT.index(
    "/* M273: fetch, verify and apply one fast-forward pull")]

for token in (
    "fline=strip(fetchremotes.fi)",
    "fname=word(fline,1)",
    "GIT FETCH: invalid remote name in configured list",
    "fetchname.fetchcount=fname",
):
    assert token in FETCH, token

for number, line in enumerate(GIT.splitlines(), 1):
    assert len(line) <= 80, (number, line)

print("M321 FETCH PARSE HOST GUARDS PASS 6")
