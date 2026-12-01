#!/usr/bin/env python3
"""Host guard for minimal CMS-native commit hooks."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

CSR = GIT[GIT.index("if command = 'COMMIT-STAGED-REF' then do"):GIT.index(
    "if command = 'COMMIT-CURRENT' then do")]
CSTAGED = GIT[GIT.index("if command = 'COMMIT-STAGED' then do"):GIT.index(
    "if command = 'COMMIT' then do")]
MERGE = GIT[GIT.index("if mgrc\\=0 then do\n      say 'GIT MERGE: preflight failed; branch unchanged'"):GIT.index(
    "/* Replay one single-parent commit onto the current branch. */")]
CPRV = GIT[GIT.index("if command='CHERRY-PICK' | command='REVERT' then do"):GIT.index(
    "/* M308: single-slot stash of tracked worktree changes. */")]
MCONT = GIT[GIT.index("mergecontinue:"):GIT.index("mergeancestor:")]

for token in (
    "'STATE PRECOMMT EXEC' objectfm",
    "address command 'EXEC PRECOMMT' objectfm",
    "GIT: pre-commit hook failed RC",
    "'STATE POSTCOMT EXEC' objectfm",
    "address command 'EXEC POSTCOMT' objectfm",
    "GIT: post-commit hook failed RC",
):
    assert token in CSR, token
    assert token in CPRV, token
    assert token in MCONT, token

for token in (
    "'STATE PRECOMMT EXEC' objectfm",
    "GIT: pre-commit hook failed RC",
    "EXEC GITWT --FM' objectfm 'COMMIT' nvopts",
):
    assert token in CSTAGED, token

for token in (
    "'STATE PRECOMMT EXEC' objectfm",
    "GIT: pre-commit hook failed RC",
    "'STATE POSTCOMT EXEC' objectfm",
    "GIT: post-commit hook failed RC",
):
    assert token in MERGE, token

PULL = GIT[GIT.index("if pullupdated=0 then do"):GIT.index(
    "say 'PULL COMPLETE' pullremote branchfromremote")]
for token in ("'STATE PRECOMMT EXEC' objectfm",
              "MERGE-COMMIT-STACK"):
    assert token in GIT, token
for token in ("'STATE POSTCOMT EXEC' objectfm",
              "pulltarget\\=pullold"):
    assert token in PULL, token

for number, line in enumerate(GIT.splitlines(), 1):
    assert len(line) <= 80, (number, line)

print("COMMIT HOOKS HOST GUARDS PASS 25")
