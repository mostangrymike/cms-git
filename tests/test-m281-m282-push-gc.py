#!/usr/bin/env python3
"""M281/M282: host source guards for GIT PUSH and GIT GC/REPACK.

No live remote is contacted.  These checks verify routing, safety
invariants, and structural properties of the CMS EXEC sources.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()
PUSH = (ROOT / "src" / "GITPUSH.EXEC").read_text()
GC = (ROOT / "src" / "GITGC.EXEC").read_text()
IMP = (ROOT / "src" / "GITIMP.EXEC").read_text()
REMOT = (ROOT / "src" / "GITREMOT.EXEC").read_text()
CRED = (ROOT / "src" / "GITCRED.EXEC").read_text()

# Revision peeling runs in a private REXX variable pool; expose the
# configured object filemode so peeltocommit can verify the resolved object.
resolve_start = GIT.index("resolvetagtarget: procedure")
resolve_end = GIT.index("resolvestart: procedure", resolve_start)
resolve_block = GIT[resolve_start:resolve_end]
assert "resolvetagtarget: procedure expose rs. objectfm" in resolve_block
assert "call peeltocommit resolvedoid" in resolve_block

# Routing in GIT.EXEC.
assert "if command = 'REMOTE' then do" in GIT
assert "address command 'EXEC GITREMOT --FM' objectfm rest" in GIT
assert "if command = 'CREDENTIAL' then do" in GIT
assert "call gitcredential rest" in GIT
assert "address command 'EXEC GITCRED' rest" not in GIT
assert "gitcredential:" in GIT
for helper in ("gc_storecredential:", "gc_readcredential:",
               "gc_validsecret:", "gc_validuser:"):
    assert helper in GIT
assert "gc_tokenalphabet=" in GIT
assert "if command = 'GC' | command = 'REPACK' then do" in GIT
assert "'EXEC GITGC --FM' objectfm command rest" in GIT
assert "'EXEC GITPUSH --FM' objectfm rest" in GIT

# GITPUSH routes through GITPMK BUILD and git-receive-pack.
assert "EXEC GITPMK BUILD" in PUSH
assert "git-receive-pack" in PUSH
assert "info/refs?service=git-receive-pack" in PUSH

# Advertised remote tips are excluded from the local closure walk so a
# shallow repository never needs objects only reachable through them.
assert "remotehave.0=0" in PUSH
assert "remotehave.remotehavex=rhold" in PUSH
assert "if translate(current)=remotehave.rhi then do" in PUSH
assert PUSH.index("remotehave.0=0") < PUSH.index("call walk_commit localtip")

# Large packs are coalesced before Socket('Send'); a per-record send costs
# minutes on CMS and lets the peer time out mid-upload.
assert "bufhex=bufhex||phrec" in PUSH
assert "length(bufhex)>=65536" in PUSH
assert "call sendpackbuf" in PUSH
assert "sendpackbuf: procedure expose s" in PUSH
assert "boff=boff+bsent" in PUSH
assert "rawrec=x2c(phrec)" not in PUSH

# A ref-only update (target already on the remote under another ref) must
# not be rejected just because the local closure walk found nothing new.
assert "zeroobj=1" in PUSH
assert "no new objects; building empty pack" in PUSH
assert "no objects to push" not in PUSH
assert "if zeroobj=1 then do" in PUSH
# A ref-only update sends the canonical zero-object pack, computed here
# independently so a stale or mistyped trailer cannot pass.
import hashlib
hdr = b"PACK" + (2).to_bytes(4, "big") + (0).to_bytes(4, "big")
expected = (hdr + hashlib.sha1(hdr).digest()).hex().upper()
packed = "".join(
    line.strip().strip("'").strip(",")
    for line in PUSH.splitlines()
    if "5041434B0000000200000000" in line or "029D0882" in line)
assert "5041434B0000000200000000" in PUSH
assert expected[24:] in packed.replace("||", ""), (expected, packed)

# Tracking updates use the guarded REF2 compare-and-swap updater only after
# the remote accepts the exact intended ref.
assert "remote=strip(remote)" in PUSH
assert "remote=word(REMOTEREC.ri,2)" in PUSH
assert "trackold=zeros" in PUSH
assert "'EXEC GITUPD --FM' objectfm trackingref newtrackoid trackold" in PUSH
assert "remote accepted but tracking-ref CAS failed" in PUSH
assert "DISKW GITREF2 REPO" not in PUSH
assert "if strip(substr(msg,4))=localbranch then pushok=1" in PUSH
assert "unexpected ref acceptance" in PUSH

# Response bodies often arrive in a later TCP segment than the headers;
# the push HTTP feeder must route BODY state to the body parser.
start = PUSH.index("httpfeed_push:")
end = PUSH.index("httpfeed_push_body:", start)
feeder = PUSH[start:end]
assert "if hstate='BODY' then do" in feeder
assert "call httpfeed_push_body hx" in feeder
assert "if hstate\\='BODY' then do" not in feeder
# report-status must be requested with a properly LF-terminated pkt-line.
assert "datahex=datahex||result||'0A'" in PUSH

# A fast-forward proof failure (including a shallow local history that
# cannot reach the remote tip) must refuse, not push optimistically.
assert "cannot prove fast-forward; remote tip is not in" in PUSH
assert "refusing non-fast-forward update" in PUSH
assert "ancestry check failed" not in PUSH

# Credential requirement and no credential echoing.
assert "valid GitHub credential required for push" in PUSH
assert "STATE GHCRED REPO' objectfm" in PUSH
assert "STATE GITMETA REPO' objectfm" in PUSH
assert "STATE GITREMOT REPO' objectfm" in PUSH
assert "DISKR GITREF2 REPO' objectfm" in PUSH
assert "Authorization: Basic" in PUSH
assert "Bearer" not in PUSH

# Discovery must be authenticated and use receive-pack advertisement.
assert "call authheader" in PUSH
assert "application/x-git-receive-pack-advertisement" in PUSH
assert "application/x-git-upload-pack-advertisement" not in PUSH
for src, name in ((PUSH, "GITPUSH"), (CRED, "GITCRED"),
                  (GIT, "GIT")):
    for line in src.splitlines():
        if "say" not in line.lower():
            continue
        stripped = re.sub(r"'[^']*'", "", line)
        low = stripped.lower()
        if any(w in low for w in ("token", "secret", "password", "apikey", "api key")):
            raise SystemExit(name + " echoes a secret: " + line)

# Fast-forward / ancestry refusal.
assert "ANCESTOR YES" in PUSH
assert "not a fast-forward; remote has diverged" in PUSH
assert "GITVREF --FM' objectfm 'IS-ANCESTOR" in PUSH
assert "GITVREF --FM' objectfm 'IS-ANCESTOR-STACK" in PUSH
assert "queue remoteadoid" in PUSH
assert "queue localtip" in PUSH
assert "'MAKEBUF'" in PUSH
assert "'DROPBUF' ancbuf" in PUSH

# Force-with-lease compares the tracking-ref or explicit expectation with the
# fresh advertisement before bypassing the fast-forward policy.
assert "pushmode='LEASE'" in PUSH
assert "leaseexpect=trackold" in PUSH
assert "leaseexpect\\=remoteexpect" in PUSH
assert "force-with-lease expectation is stale" in PUSH
assert PUSH.index("leaseexpect\\=remoteexpect") < PUSH.index("call walk_commit localtip")

# Remote deletion requires the advertised capability and exact old OID, sends
# a zero target with the canonical empty PACK, and leaves local refs unchanged.
assert "pushmode='DELETE'" in PUSH
assert "deletecapable=1" in PUSH
assert "remote does not advertise delete-refs" in PUSH
assert "if pushmode='DELETE' then newpushoid=zeros" in PUSH
assert "validpushref:" in PUSH
assert "refs/tags/" in PUSH

# Reachability walk is defined and invoked.
assert "walk_commit:" in PUSH
assert "walk_tree:" in PUSH
assert "call walk_commit localtip" in PUSH
assert "call walk_tree treeoid" in PUSH
assert "call walk_tree treeoid" in GC

# Annotated tag refs are retained in the pack and their verified targets are
# enqueued through the same bounded commit walk; malformed or mismatched tag
# objects fail closed before their target is followed.
gcwalk_start = GC.index("walk_commit: procedure")
gcwalk_end = GC.index("walk_tree: procedure", gcwalk_start)
gcwalk = GC[gcwalk_start:gcwalk_end]
for token in (
    "if ctype='TAG' then do",
    "EXEC GIT --FM' objectfm 'VERIFY-OBJECT' current",
    "left(cdata,14)\\='6F626A65637420'",
    "substr(cdata,95,2)\\='0A'",
    "call asciitocms substr(cdata,15,80)",
    "cqueue.cqueuex=tagtarget",
    "if ctype\\='COMMIT' then do",
):
    assert token in gcwalk, token
if not (gcwalk.index("if ctype='TAG' then do") <
        gcwalk.index("if ctype\\='COMMIT' then do") <
        gcwalk.index("/* Parse tree OID")):
    raise SystemExit("GITGC must peel tag refs before requiring a commit")

# Commit body parsing decodes the 80-column hex-encoded ASCII OID.
for src, name in ((PUSH, "GITPUSH"), (GC, "GITGC")):
    # Commit OIDs are ASCII hex text; decode via asciitocms (X2C alone
    # yields EBCDIC code points), not bare substring or x2c.
    assert "call asciitocms substr(cdata,treepos+10,80)" in src
    assert "call asciitocms substr(cdata,ppos+14,80)" in src
    assert "treeoid=translate(result)" in src
    assert "poid=translate(result)" in src
    assert "ppos=ppos+96" in src
    assert "translate(x2c(substr(cdata,treepos+10,80)))" not in src
    assert "translate(x2c(substr(cdata,ppos+14,80)))" not in src
    assert "substr(cdata,treepos+10,40)" not in src
    assert "substr(cdata,ppos+14,40)" not in src
    assert "asciitocms: procedure" in src

# REXX resolves stem.stem.0 as a distinct compound variable, not stem.<n>,
# so object queues must index through an explicit counter variable.
FACT = (ROOT / "src" / "GITFACT.EXEC").read_text()
for src, name in ((PUSH, "GITPUSH"), (GC, "GITGC"), (FACT, "GITFACT")):
    bad = re.findall(r"(?m)^[ \t]*([A-Za-z_]\w*)\.\1\.0=", src)
    assert not bad, (name, bad)

# GITGC pack naming and prune/repack semantics.
assert "PACK'||right(packnum,4,'0')" in GC
assert "if cmd='GC' & prune=1 then do" in GC
assert "isreach=0" in GC
assert "'ERASE' objfn 'GITOBJ' objectfm" in GC
assert "'STATE' packfn 'PACK' objectfm" in GC
assert "if cmd='GC' & prune=1 & packlimit>0 then do" in GC
assert "LIMIT cannot be combined with --prune=now" in GC
assert "if cmd='REPACK' & repack_delete=1 & packlimit>0 then do" in GC
assert "LIMIT cannot be combined with -d" in GC
for token in ("'PIPE CMS QUERY FILEDEF | STEM GCFDEF.'",
              "FILEDEF already active for", "'STATE OBJOUT STAGE' objectfm",
              "packneedbytes=packsourcebytes*6+4194304",
              "if gcfree<packneedblocks then do"):
    assert token in GC, token
preflight_end = GC.index("'EXECIO' sn 'DISKW' stagefn 'STAGE'")
assert GC.index("'PIPE CMS QUERY FILEDEF | STEM GCFDEF.'") < preflight_end
assert GC.index("if gcfree<packneedblocks then do") < preflight_end
assert "if opt='-D' then repack_delete=1" in GC
assert "if opt='-A' then repack_all=1" in GC
assert "if opt='--AGGRESSIVE' then do" in GC
assert "--aggressive is not implemented" in GC
# Incremental repack: default REPACK packs only loose reachable objects and
# leaves existing packs intact; -a packs the full reachable closure.
assert "repack_all=0" in GC
assert "if cmd='REPACK' & repack_all=0 then do" in GC
assert "GIT REPACK: incremental;" in GC
assert "no loose reachable objects; nothing to pack" in GC
assert "if (cmd='GC' & prune=1) |" in GC
assert "cmd='REPACK' & repack_delete=1 & repack_all=1" in GC

# M299: every pack is verified and left readable before anything is deleted.
# GITPCHK re-hashes the pack, GITPIMP reimports it into a retained stage,
# GITPIDX indexes that stage, and GITPIMP VERIFY re-reads every object; the
# retained stage/index pair plus the GITPACKS registry keep packed objects
# readable through GITPCAT after their loose copies are removed.
for token in (
    "'PIPE CMS GITPCHK | STEM PV.'",
    "'PIPE CMS GITPIMP IMPORT CHECKED | STEM IMP.'",
    "'PIPE CMS GITPIDX BUILD CHECKED | STEM BIX.'",
    "'PIPE CMS GITPIMP VERIFY' packed '| STEM VF.'",
    "'FILEDEF OBJOUT DISK' packfn 'STAGE' objectfm '(RECFM V LRECL 4096'",
    "'FILEDEF IDXOUT DISK' packfn 'INDEX' objectfm '(RECFM V LRECL 80'",
    "call packregistry packfn",
    "call packregistry packfn,0",
    "call packregistry packfn,1",
    "call removeoldpacks packfn",
    "'LISTFILE PACK* PACK '||objectfm||' (STACK'",
    "parse upper arg regfn,replaceold",
    "call packcleanup",
    "GITPACKS REPO",
    "M171 PACK VERIFY PASS",
    "M173 PACK IMPORT PASS",
    "M174 INDEX BUILD PASS",
    "M173 STAGE VERIFY PASS",
):
    assert token in GC, token
verified_at = GC.index("pack' packfn 'verified and readable")
append_registry_at = GC.index("call packregistry packfn,0")
remove_old_at = GC.index("call removeoldpacks packfn")
registry_at = GC.index("call packregistry packfn,1")
assert verified_at < append_registry_at < remove_old_at < registry_at
for erase in ("removed' dupes 'loose copy(ies) of packed objects",
              "pruning unreachable loose objects"):
    assert registry_at < GC.index(erase), erase
# -d removes only verified packed duplicates; GC --prune also drops
# unreachable objects.  LIMIT can never combine with pruning.
assert "(cmd='GC' & prune=1) | (cmd='REPACK' & repack_delete=1)" in GC
for token in ("call readgcpacked current", "call readgcpacked oidcur",
              "readgcpacked: procedure", "PACK-READ",
              "objtype=gcobjtype", "ctype=gcobjtype",
              "LISTFILE PACK* PACK"):
    assert token in GC or token in GIT, token
walkstart = GC.index("walk_commit: procedure")
walkend = GC.index("walk_tree: procedure", walkstart)
walk = GC[walkstart:walkend]
assert walk.index("if cmtstate=28 then do") < walk.index(
    "call readgcpacked current")
assert GC.index("call readgcpacked oidcur") < GC.index("objtype=gcobjtype")
first_repo_read = GC.index("'STATE GITMETA REPO' objectfm")
for guard in (
    "LIMIT cannot be combined with --prune=now",
    "LIMIT cannot be combined with -d",
    "Usage: GIT REPACK [-a] [-d] [LIMIT=n]",
    "--aggressive is not implemented",
):
    assert GC.index(guard) < first_repo_read, guard
assert "deleting packed loose objects" not in GC

# M299: the loose-object reader falls back to verified pack stage/index
# pairs through GITPCAT CAT, and independently re-hashes the result.
for token in (
    "call packread oid",
    "packread: procedure",
    "catcmd='PIPE CMS GITPCAT CAT'||' '||proid||' | STEM PR.'",
    "GITPACKS REPO",
    "parsecat:",
    "M175 PACK CAT PASS",
    "call hashstored pctype,pchex",
    "result \\= pcoid",
):
    assert token in GIT, token
loose_miss = GIT.index("call packread oid")
assert loose_miss < GIT.index("say 'GIT: object not found' oid")
# A malformed registry record must fail closed rather than skip the pack.
pr_start = GIT.index("packread: procedure")
pr_end = GIT.index("parsecat:", pr_start)
pr_block = GIT[pr_start:pr_end]
assert "return 'ERROR'" in pr_block
assert "verify(prname,'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789@$#')\\=0" in pr_block

# GITIMP must resolve the configured object disk instead of assuming A.
assert "'STATE GITMETA REPO' objectfm" in IMP
assert "objectfm=translate(word(impmeta.mi,2))" in IMP
assert "'STATE' objfn 'GITOBJ' objectfm" in IMP
assert "'DISKW' objfn 'GITOBJ' objectfm" in IMP
assert "'ERASE' objfn 'GITOBJ' objectfm" in IMP
assert "'GITOBJ A'" not in IMP

# Bounded validation: LIMIT=n truncates the reachable closure before packing,
# and cannot enable pruning of objects omitted from that partial pack.
assert "if left(opt,6)='LIMIT='" in GC
assert "objlist.0=packlimit" in GC
assert "LIMIT active; packing" in GC

# Pack staging contract: text type codes, OBJSTG handoff, hex OBJOUT
# promoted to PACKnnnn, and staging cleanup.
assert "stagefn='OBJSTG'" in GC
assert "if objtype='COMMIT' then objcode=1" in GC
assert "else if objtype='TREE' then objcode=2" in GC
assert "else if objtype='BLOB' then objcode=3" in GC
assert "else if objtype='TAG' then objcode=4" in GC
assert "stgout.sn='OBJ' objcode objsize oidcur" in GC
assert "'EXEC GITPMK BUILD' objectfm" in GC
assert "'RENAME OBJOUT STAGE' objectfm packfn 'PACK' objectfm" in GC
assert "'ERASE' stagefn 'STAGE' objectfm" in GC

# Prefer the native GITPMKC module when present, falling back to REXX.
assert "'STATE GITPMKC MODULE G'" in GC
assert "nativepmk=(rc=0)" in GC
assert "'GITPMKC BUILD HEX'" in GC
assert "(RECFM V LRECL 255" in GC
for line in GC.splitlines():
    if "ERASE" in line and "GITREF" in line:
        raise SystemExit("GITGC must not erase refs: " + line)

# REF2 header validation must compare a single word to a single word.
assert "word(REF2.1,1)\\='REF2'" in PUSH
assert "word(REF2.1,1)\\='REF2'" in GC
assert "word(REF2.1,2)\\='1'" in PUSH
assert "word(REF2.1,2)\\='1'" in GC
assert "word(REF2.1,1)\\='REF2 1'" not in PUSH
assert "word(REF2.1,1)\\='REF2 1'" not in GC

# 80-column checks.
for src, name in ((GIT, "GIT.EXEC"), (PUSH, "GITPUSH"), (GC, "GITGC"),
                  (REMOT, "GITREMOT"), (CRED, "GITCRED")):
    for number, line in enumerate(src.splitlines(), 1):
        if len(line) > 80:
            raise SystemExit("%s line %d exceeds 80 columns (%d)" % (name, number, len(line)))

# Credential import surface.
assert "GHCRED" in CRED


# M281 pack-build: literal OBJSTG STAGE, numeric type codes, single DISKW.
assert "stagefn='OBJSTG'" in PUSH
assert "if objtype='COMMIT' then objcode=1" in PUSH
assert "else if objtype='TREE' then objcode=2" in PUSH
assert "else if objtype='BLOB' then objcode=3" in PUSH
assert "else if objtype='TAG' then objcode=4" in PUSH
assert "stgout.sn='OBJ' objcode objsize oidcur" in PUSH
assert "'EXECIO' sn 'DISKW' stagefn 'STAGE' objectfm '1 (STEM STGOUT. FINIS'" in PUSH
assert "DISKW' stagefn 'STAGE' objectfm||' 1 (STEM STGOUT. FINIS'" not in PUSH

# M281 pack-build: prefer native GITPMKC HEX, fallback REXX GITPMK BUILD.
assert "'STATE GITPMKC MODULE G'" in PUSH
assert "'GITPMKC BUILD HEX'" in PUSH
assert "(RECFM V LRECL 255" in PUSH
assert "'RENAME OBJOUT STAGE' objectfm pack 'PACK' objectfm" in PUSH

# M281 receive-pack body: pkt framing via toasciihex, report-status,
# Content-Length/User-Agent; pack bytes appended as raw hex (no word(,2),
# no toasciihex of packhex).
assert "report-status" in PUSH
assert "call toasciihex 'Content-Length: '" in PUSH
assert "call toasciihex 'User-Agent: git/cms-git'" in PUSH
assert ("cmdtxt=oldoid||' '||localtip||' '||localbranch" in PUSH or
        "cmdtxt=translate(oldoid" in PUSH)
assert "toasciihex ' report-status" in PUSH or "toasciihex 'report-status'" in PUSH
# pack bytes sent as raw hex from records (streamed), no toasciihex/word(,2)
assert "toasciihex packhex" not in PUSH
assert "word(PACKHEX.pi,2)" not in PUSH
assert "strip(translate(PACKHEX.pi))" in PUSH
assert "x2c(wire)" in PUSH

# M281 response: chunk+pkt reassembly for report-status.
assert "pktfeed_push:" in PUSH
assert "call pktfeed_push cpiece" in PUSH
assert "call pktlen substr(line,1,8)" in PUSH

print("M281 PUSH AND M282 GC/REPACK HOST SOURCE GUARDS PASS")
