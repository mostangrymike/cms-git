#!/usr/bin/env python3
"""Host guard for packed-only object availability.

`GIT REPACK -d` can leave a repository whose only copy of an old commit is
inside a pack. Two readers assumed a loose GITOBJ:

- IMPORT-OBJECT read only the native GITFIX/GITREC store.
- GITUPD requirecommit assumed the first PACK-READ output lines were OID/TYPE,
  but a loose miss prints a DMSSTT002E line first.

Both must fall back to PACK-READ and tolerate extra CMS message lines.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
UPD = (ROOT / "src" / "GITUPD.EXEC").read_text()
WT = (ROOT / "src" / "GITWT.EXEC").read_text()

for token in (
    "call gi_packread",
    "gi_packread: procedure expose gi_oid gi_typ gi_body objectfm,",
    "'PACK-READ' gi_oid",
    "pr_line='PACK-READ PASS'",
    "if pr_oid\\=gi_oid | pr_pass\\=1 then return 'ERROR'",
    "if pr_size\\=length(pr_body)%2 then return 'ERROR'",
    "gi_typ=wordpos(pr_type,'COMMIT TREE BLOB TAG')",
    "gi_meta=1",
    "GITIMP: object not available loose or packed",
    "GITIMP: loose object verification failed",
):
    assert token in GIT, token

for token in (
    "rcseen=0",
    "if rcline='PACK-READ PASS' then rcpass=1",
    "if rcseen\\=1 | rcpass\\=1 then return 'ERROR'",
    "rctype=translate(word(rcline,2))",
    "if rctype\\='COMMIT' then do",
):
    assert token in UPD, token
assert "word(obj.1,1)" not in UPD, "requirecommit regressed to fixed positions"

READLOOSE = WT[WT.index("readloose:\n"):WT.index("splitpath:\n")]
for token in (
    "'PACK-READ' readid",
    "readbytes=readbytes+length(prval)%2",
    "readchunk.readchunks=readbuf",
    "if readtype\\='BLOB' | fullflag='FULL' then,",
):
    assert token in READLOOSE, token
assert "if readhex\\='' then do" not in READLOOSE, "packed chunks not materialized"

for name, source in (("GIT.EXEC", GIT), ("GITUPD.EXEC", UPD),
                     ("GITWT.EXEC", WT)):
    for number, line in enumerate(source.splitlines(), 1):
        assert len(line) <= 80, (name, number, line)

print("PACKED-ONLY OBJECT AVAILABILITY HOST GUARDS PASS 20")
