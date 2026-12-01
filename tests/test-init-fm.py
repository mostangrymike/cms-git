#!/usr/bin/env python3
"""Host guard: GIT INIT honors top-level --FM and existing filemode arg."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

INIT = GIT[GIT.index("if command = 'INIT' then do"):GIT.index(
    "/* M262: repository-local HTTPS remote metadata")]

for token in (
    "topfm=objectfm",
    "parse var rest initarg1 initarg2 initextra",
    "Usage: GIT --FM <repository-filemode> INIT [branch]",
    "if initarg1 = '' then do",
    "objectfm=topfm",
    "else if length(initarg1)=1 &,",
    "verify(initarg1,'ABCDEFGHIJKLMNOPQRSTUVWXYZ')=0 &,",
    "initarg1\\='D' & initarg1\\='S' then do",
    "objectfm=initarg1",
    "initbranch=initarg2",
):
    assert token in INIT, token

for number, line in enumerate(GIT.splitlines(), 1):
    assert len(line) <= 80, (number, line)

print("INIT --FM HOST GUARDS PASS 11")
