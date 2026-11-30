#!/usr/bin/env python3
"""M327 guards: deepen/unshallow request and sidecar refresh."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POST = (ROOT / "src" / "GITPOST.EXEC").read_text()
FPACK = (ROOT / "src" / "GITFPACK.EXEC").read_text()
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

# GITPOST sends the client's current shallow roots before the deepen request.
for token in ("deepend=0", "depth=2147483647",
              "if depth>0 & (have='' | deepend=1) then do",
              "shqline='shallow '||shalreq.shqi",
              "deepen='deepen '||depth",
              "shalldone=0", "x2c('30303039646F6E650A')",
              "length(ppay)<96 | length(ppay)>98",
              "if chunkdone=1 & cstate='DONE' & hstate='BODY' then leave"):
    assert token in POST, token
order = POST.index("shqline='shallow '")
assert order < POST.index("deepen='deepen '", order)

# A deepen replaces the sidecar only after copying it to a numbered backup.
for token in ("if shallows>0 | (refresh=1 & unshallows>0) then do",
              "shname='GITSHAL B'||right(shbi,2,'0')",
              "'COPYFILE GITSHAL REPO' objectfm shname objectfm",
              "'ERASE GITSHAL REPO' objectfm",
              "FETCH POST SHALLOW BACKUP"):
    assert token in POST, token

# GITFPACK forwards explicit depth plus the persisted roots and asks for
# refresh; a plain HAVE fetch stays incremental.
for token in ("deepend=0", "depth=2147483647",
              "postopt=' DEPTH '||depth||' REFRESH'",
              "UNSHALLOW"):
    assert token in FPACK, token

# GIT PULL accepts the options, clears a stale index, and indexes the deep
# pack so cold ancestors stay readable.
for token in ("pullunshallow=0", "pulldepth=0",
              "pullkw='--UNSHALLOW' | pullkw='UNSHALLOW'",
              "fetchcmd=fetchcmd||' UNSHALLOW'",
              "fetchcmd=fetchcmd||' DEPTH '||pulldepth",
              "stale.5=pullpack 'OIDX' objectfm",
              "'PACK-INDEX' pullpack"):
    assert token in GIT, token

print("M327 DEEPEN/UNSHALLOW SOURCE GUARDS PASS 27")
