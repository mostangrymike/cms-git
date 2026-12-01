#!/usr/bin/env python3
"""Host guard: GIT INIT/CLONE honor top-level --FM."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

INIT = GIT[GIT.index("if command = 'INIT' then do"):GIT.index(
    "/* M262: repository-local HTTPS remote metadata")]
CLONE = GIT[GIT.index("if command='CLONE' then do"):GIT.index(
    "call parsecloneurl cloneurl")]

for token in (
    "topfm=objectfm",
    "parse var rest initarg1 initarg2 initextra",
    "Usage: GIT --FM <repository-filemode> INIT [branch]",
    "objectfm=topfm",
    "else if length(initarg1)=1 &,",
    "objectfm=initarg1",
    "initbranch=initarg2",
):
    assert token in INIT, token

for token in (
    "fmexplicit=1",
    "Usage: GIT --FM <repository-filemode> CLONE <https-url>",
    "if fmexplicit=1 & arg1fm=1 & arg1\\=objectfm then do",
    "GIT CLONE: use either --FM or repository-filemode argument",
    "clonefm=objectfm",
    "clonebridgearg=clonearg1",
    "parse source . . . . . . . srcenv .",
    "Repository filemode:",
    "parse external clonearg1",
):
    assert token in CLONE, token

for number, line in enumerate(GIT.splitlines(), 1):
    assert len(line) <= 80, (number, line)

print("INIT/CLONE --FM HOST GUARDS PASS 19")
