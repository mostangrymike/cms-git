#!/usr/bin/env python3
"""Host guard for variable-length workfile replacement in GITWT.

Rewriting an existing fixed-length CMS workfile pads framed records with
EBCDIC blanks (0x40), so HASH-WORKFILE hashes the padding and rejects the
pull/reset/checkout. writework must erase the old file before DISKW.
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WT = (ROOT / "src" / "GITWT.EXEC").read_text()

WRITEWORK = WT[WT.index("writework:\n"):WT.index("workoid:\n")]
for token in ("'STATE' wfn wft wfm", "'ERASE' wfn wft wfm",
              "GITWT: cannot replace CMS workfile",
              "'EXECIO' rec.0 'DISKW' wfn wft wfm"):
    assert token in WRITEWORK, token
assert WRITEWORK.index("'ERASE' wfn wft wfm") < WRITEWORK.index("DISKW")

for token in ("GITWT: pull hash failed for", "GITWT: expected",
              "GITWT: got", "GITWT: workfiles restored"):
    assert token in WT, token

for number, line in enumerate(WT.splitlines(), 1):
    assert len(line) <= 80, (number, line)


def blob(oid_bytes):
    return hashlib.sha1(b"blob %d\0" % len(oid_bytes) + oid_bytes).hexdigest()


clean = b"two more\n"
padded = b"two more" + b"\x40" * 71 + b"\n"
assert blob(clean) != blob(padded), "padding must change the blob OID"

print("WORKFILE REPLACE HOST GUARDS PASS 9")
