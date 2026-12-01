#!/usr/bin/env python3
"""Host guard for minimal CMS-native commit hooks."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

CSR = GIT[GIT.index("if command = 'COMMIT-STAGED-REF' then do"):GIT.index(
    "if command = 'COMMIT-CURRENT' then do")]

for token in (
    "'STATE PRECOMMT EXEC' objectfm",
    "address command 'EXEC PRECOMMT' objectfm",
    "GIT: pre-commit hook failed RC",
    "GIT: cannot inspect pre-commit hook RC",
    "'STATE POSTCOMT EXEC' objectfm",
    "address command 'EXEC POSTCOMT' objectfm",
    "GIT: post-commit hook failed RC",
    "GIT: cannot inspect post-commit hook RC",
):
    assert token in CSR, token

for number, line in enumerate(GIT.splitlines(), 1):
    assert len(line) <= 80, (number, line)

print("COMMIT HOOKS HOST GUARDS PASS 10")
