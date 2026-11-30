#!/usr/bin/env python3
"""M326 guards: packed-ancestor LOG and FSCK shallow/index consumption."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src/GIT.EXEC").read_text()
VREF = (ROOT / "src/GITVREF.EXEC").read_text()

# PACK-VERIFY is the hash-only cold verification companion to PACK-READ.
for token in ("command = 'PACK-READ' | command = 'PACK-VERIFY' then do",
              "if command='PACK-VERIFY' then do",
              "say storedoid 'OK'"):
    assert token in GIT, token

# LOG reads packed commits before calling the shallow-boundary classifier.
readll = VREF[VREF.index("readllobj:\n"):VREF.index("/* Read one packed")] \
    if "/* Read one packed" in VREF else ""
assert readll, "readllobj section missing"
assert "call readllcold" in readll, "readllobj does not try the cold path"
assert readll.index("call readllcold") < readll.index("call llmissing")
assert "PACKED ANCESTOR NOT READABLE" not in VREF

for token in ("'PACK-READ' ll_id", "'PACK-READ PASS'",
              "readllcold:\n", "verifyllcold:\n",
              "'PACK-VERIFY' ll_id"):
    assert token in VREF, token

# FSCK validates the shallow sidecar and every compact index count.
for token in ("STATE GITSHAL REPO", "FSCK SHALLOW ROOTS",
              "FSCK INDEX", "word(fsih.1,1)\\='IDX1'",
              "compact index count does not match PACK"):
    assert token in GIT, token

# PACK-INDEX writes only IDX1/IDX records, never raw GITFIN progress lines.
assert "'1 (STEM PIXIDX. FINIS'" in GIT
assert "'1 (STEM PIXOUT. FINIS'" not in GIT

print("M326 COLD LOG AND FSCK SOURCE GUARDS PASS 13")
