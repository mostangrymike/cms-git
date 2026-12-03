#!/usr/bin/env python3
"""M273/M274/M301: host guards for GIT CLONE, PULL and local MERGE.

No live remote or CMS target is contacted.  These checks pin the
usability and safety properties that the clone/pull/merge paths rely on:

* clone resolves the remote default branch instead of assuming "main";
* clone and no-argument pull honour a configurable bridge endpoint;
* repository state and fetch artifacts use G, with a post-fetch free-space
  check before importing a pack;
* failed clone setup removes the remote record so a retry is clean.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
GIT = (ROOT / "src" / "GIT.EXEC").read_text()

# Routing.
assert "if command='PULL' then do" in GIT
for token in ("if command = 'PACK-INDEX' then do", "'PIPE CMS GITFIN CAT'",
              "'LISTFILE * PACK' objectfm '(STACK'", "pclimit=16777216",
              "pcsize>pclimit"):
    assert token in GIT, token
assert "if command='CLONE' then do" in GIT
assert "if command='PUSH' then do" in GIT
assert "if command='MERGE' then do" in GIT
merge = GIT.split("if command='MERGE' then do", 1)[1].split("\nend\n", 1)[0]
for token in (
    "Usage: GIT MERGE <branch>",
    "call validbranch mrgarg",
    "call localbranchtip mrgcurrent",
    "call localbranchtip mrgarg",
    "call mergeancestor mrgold,mrgnew",
    "call mergeancestor mrgnew,mrgold",
    "EXEC GITVREF --FM' objectfm 'MERGE-BASE",
    "EXEC GITWT --FM' objectfm 'CHECK-MERGE",
    "EXEC GITWT --FM' objectfm 'MERGE-COMMIT",
    "EXEC GITUPD --FM' objectfm 'PULL-HEAD",
    "EXEC GITUPD --FM' objectfm 'MERGE-HEAD",
    "MERGE COMPLETE",
):
    assert token in merge, token
for token in ("GITFPACK", "GIT FETCH-IMPORT", "GIT REMOTE"):
    assert token not in merge, token
assert not any(line.rstrip().endswith(",") and not line.rstrip().endswith(("|,", "&,"))
               for line in merge.splitlines())
assert "mergeancestor:" in GIT
ancestor_helper = GIT.split("mergeancestor:", 1)[1].split("localbranchtip:", 1)[0]
assert not any(line.rstrip().endswith(",") and not line.rstrip().endswith(("|,", "&,"))
               for line in ancestor_helper.splitlines())
assert "parse upper arg maancestor,madescendant" in ancestor_helper
assert "queue maancestor" in ancestor_helper
assert "queue madescendant" in ancestor_helper
assert "macmd='EXEC GITVREF --FM' objectfm 'IS-ANCESTOR-STACK'" in ancestor_helper
assert "'MAKEBUF'" in ancestor_helper
assert "'DROPBUF' mabuf" in ancestor_helper
assert "queue mrgold" in merge
assert "queue mrgnew" in merge
assert "mgcmd='EXEC GITVREF --FM' objectfm 'MERGE-BASE-STACK'" in merge
assert "mgcmd='EXEC GITWT --FM' objectfm 'CHECK-MERGE-STACK'" in merge
assert "mgcmd='EXEC GITWT --FM' objectfm 'MERGE-COMMIT-STACK'" in merge
assert merge.count("'MAKEBUF'") >= 3
assert merge.count("'DROPBUF' mgbuf") >= 3
assert GIT.index("if command='MERGE' then do") < GIT.index("if command='PULL' then do")
pull = GIT.split("if command='PULL' then do", 1)[1]
assert "EXEC GITVREF --FM' objectfm 'MERGE-BASE" in pull
assert "EXEC GITWT --FM' objectfm 'CHECK-MERGE" in pull
assert "EXEC GITWT --FM' objectfm 'MERGE-COMMIT" in pull
assert "PULL REMOTE TIP" in pull
assert "remote tip is not a fast-forward" not in pull

# --- INIT / initrefs: branch-aware unborn repository -------------------
assert "Usage: GIT INIT [repository-filemode [branch]]" in GIT
assert "if initbranch='' then initbranch='main'" in GIT
assert "meta.4 = 'HEAD refs/heads/'||initbranch" in GIT
assert "call initrefs initbranch" in GIT
assert "initrefs:\n   parse arg ibranch" in GIT
assert "if ibranch='' then ibranch='main'\n   'STATE GITREF2 REPO' objectfm" in GIT
assert "initial.2\\=('HEAD refs/heads/'||ibranch)" in GIT
assert "initial.2='HEAD refs/heads/'||ibranch" in GIT
assert "verify(objectfm,'ABCDEFGHIJKLMNOPQRSTUVWXYZ')" in GIT
assert "objectfm = 'D'" in GIT and "objectfm = 'S'" in GIT
# The old hardcoded main-only initialisation must be gone.
assert "meta.4 = 'HEAD refs/heads/main'" not in GIT
assert "initial.2='HEAD refs/heads/main'" not in GIT

# --- CLONE: discover the advertised default branch ---------------------
clone = GIT.split("if command='CLONE' then do", 1)[1]
clone = clone.split("\nend\n", 1)[0]
assert "EXEC GITFETCH --FM' objectfm," in clone
assert " HEAD'" in clone
assert "word(disco.ci,2)='DEFAULT'" in clone
assert "word(disco.ci,3)='BRANCH'" in clone
assert "clonebranch=substr(branchref,12)" in clone
assert "parsecloneurl:" in GIT
assert "call parsecloneurl cloneurl" in clone
assert "EXEC GIT --FM' objectfm 'INIT' clonefm clonebranch" in clone
assert "EXEC GIT --FM' objectfm 'PULL origin'," in clone
assert "if clonefm='' then clonefm='G'" not in GIT
assert "call checkrepotarget objectfm" in clone
assert "verify(clonefm,'ABCDEFGHIJKLMNOPQRSTUVWXYZ')" in GIT
assert "clonefm='D'" in GIT and "clonefm='S'" in GIT
# No hardcoded bridge endpoint or main branch in the clone command.
assert "192.168.200.1 8443" not in clone
assert "GIT PULL origin 192.168.200.1" not in GIT
assert "call validbranch 'main'" not in clone

# Discovery must not depend on GITREMOT, which requires GITMETA.  The
# remote record is added only after INIT and is rolled back on failure.
assert "EXEC GIT --FM' objectfm 'REMOTE ADD origin" in clone
assert clone.find("EXEC GITFETCH --FM' objectfm,") < clone.find("'EXEC GIT --FM' objectfm 'INIT'")
assert clone.find("'EXEC GIT --FM' objectfm 'REMOTE ADD origin'") > clone.find("'EXEC GIT --FM' objectfm 'INIT'")
assert "'ERASE GITMETA REPO' objectfm\n      'ERASE GITREF2 REPO' objectfm" in clone
assert "repository namespace is not empty" in GIT
assert "GIT CLONE: default-branch discovery framing failed" in clone

# --- Configurable bridge ------------------------------------------------
assert "readbridge:" in GIT
# Missing metadata still uses plain STATE: CMS PIPE CMS STATE did not
# propagate RC 28 on the validated target, so absence must use STATE's rc.
assert "'STATE GITMETA REPO' objectfm" in GIT
assert "'PIPE CMS STATE GITMETA REPO' objectfm" not in GIT
assert "STATE GITBRIDG CONFIG G" in GIT
assert "bridgehost='192.168.200.1'" in GIT
assert "bridgeport='8444'" in GIT
assert "parse var bridgeline.1 btag bhost bport bextra" in GIT
# No-argument pull reads the configured endpoint.
noarg = GIT.split("/* No-arg pull:", 1)[1].split("else do", 1)[0]
assert "call readbridge" in noarg
assert "pullbridge=bridgehost" in noarg
assert "pullport=bridgeport" in noarg
assert "pullpack='PULLNX01'" in noarg
assert "pullindex='PULLIX01'" in noarg
assert "pullbridge='192.168.200.1'" not in noarg

# --- Pull object disk: G is required; space is checked after fetch ------
assert "repository must use its dedicated non-A object disk" not in GIT
assert "freespace:" in GIT
assert "call freespace objectfm" in GIT
assert "needblocks=(pullbytes % 4096) * 5 + 1024" in GIT
assert "required for this pull" in GIT

# Import and activation use the selected G project disk.
FIMP = (ROOT / "src" / "GITFIMP.EXEC").read_text()
FACT = (ROOT / "src" / "GITFACT.EXEC").read_text()
for src, name in ((FIMP, "GITFIMP"), (FACT, "GITFACT")):
    assert "verify(datafm,'ABCDEFGHIJKLMNOPQRSTUVWXYZ')" in src
    assert "datafm='D'" in src and "datafm='S'" in src
    assert "verify(datafm,'BCDEFGHIJKLMNOPQRSTUVWXYZ')" not in src
# Activation must check the installer module it actually invokes.
assert "module=word('GITPIDX GITPTRE M274L5 GITPCAT',i)" in FACT
assert "GITPLOAD'" not in FACT.split("do i=1 to 4")[1].split("end",1)[0]
assert "needblocks=(pbytes % 4096) * 5 + 1024" in FIMP
assert "has' avail 'free blocks;'" in FIMP
assert "verify(datafm,'ABCDEFGHIJKLMNOPQRSTUVWXYZ')" in FIMP

# The free-space check must run before import so a full disk cannot
# produce a partial stage.
pull = GIT.split("if command='PULL' then do", 1)[1]
before_import = pull.split("'EXEC GIT FETCH-IMPORT'", 1)[0]
assert "call freespace objectfm" in before_import

# CMS diagnostics captured by PIPE must not look like worktree changes.
assert "if left(statusout.si,3)='DMS' then iterate" in GIT

# The pull path must clear stale artifacts so a failed pull is retryable.
assert "erased stale" in GIT

# Identical duplicate HEAD records are tolerated; conflicting ones are not.
VREF = (ROOT / "src" / "GITVREF.EXEC").read_text()
assert "if headref='' then headref=word(rr.i,2)" in VREF
assert "else if headref\\=word(rr.i,2) then return 'ERROR'" in VREF
assert "if words(rr.i)\\=2 | headref\\='' then return 'ERROR'" not in VREF

# --- Unborn first pull: create branch, then materialize the worktree -----
UPD = (ROOT / "src" / "GITUPD.EXEC").read_text()
WT = (ROOT / "src" / "GITWT.EXEC").read_text()
VREF = (ROOT / "src" / "GITVREF.EXEC").read_text()
assert "call readloose toid" in WT
assert "'STATE' readfn 'GITOBJ' objectfm" in WT
assert "'EXECIO * DISKR' readfn 'GITOBJ' objectfm" in WT
assert "if readbytes\\=readsize then return 'ERROR'" in WT
assert "if readtype\\='TREE' then return 'ERROR'" in WT
assert "if command='CHECK-MERGE' | command='CHECK-MERGE-STACK' then do" in WT
assert "if command='MERGE-COMMIT' | command='MERGE-COMMIT-STACK' |," in WT
assert "if command='CHECK-MERGE-STACK' then do" in WT
assert "if command='MERGE-COMMIT-STACK' |," in WT
assert "call preparemerge" in WT
assert "GITWT: merge add/add or delete/modify conflicts are unsupported" in WT
assert "GITWT: content conflict at" in WT
assert "GITWT: merge mode conflict is unsupported" in WT
assert "'-P' mergeparent" in WT
assert "if command='MERGE-BASE' | command='MERGE-BASE-STACK' then do" in VREF
assert "if command='IS-ANCESTOR' | command='IS-ANCESTOR-STACK' then do" in VREF
assert "if command='MERGE-BASE-STACK' then do" in VREF
assert "if command='IS-ANCESTOR-STACK' then do" in VREF
assert "call readparents localcurrent" in VREF
assert "call readparents remotecurrent" in VREF
assert "'PIPE CMS EXEC GIT --FM' objectfm 'PACK-READ' rpcommit '| STEM RPOUT.'" in VREF
assert "if rpend\\=1 | length(rphex)%2\\=rpsize then return 'ERROR'" in VREF
assert "ambiguous merge bases are unsupported" in VREF
assert "'PIPE CMS EXEC GIT --FM' objectfm 'PACK-READ' oid '| STEM OBJ.'" in UPD
assert "if createmode=0 & (slot=0 | localold\\=oldoid) then do" in UPD
assert "if ref='PULL-HEAD' | ref='MERGE-HEAD' | ref='RESET-HEAD' then do" in UPD
assert "if ref='PULL-HEAD' then pullkind='FAST-FORWARD'" in UPD
assert "else if ref='MERGE-HEAD' then pullkind='MERGED'" in UPD
assert "say pullkind branch oldoid newoid" in UPD
assert "ancestrycmd='EXEC GITVREF --FM' objectfm 'IS-ANCESTOR-STACK'" in UPD
assert "'EXEC GITWT --FM' objectfm 'CHECK-PULL' branch oldoid newoid" in UPD
assert "'DROPBUF' ancbuf" in UPD


def merge_blob(base, local, remote):
    if local == remote:
        return local
    if local == base:
        return remote
    if remote == base:
        return local
    raise ValueError("content conflict")


def unique_merge_base(local, remote, parents):
    def ancestors(start):
        found = set()
        todo = [start]
        while todo:
            node = todo.pop(0)
            if node in found:
                continue
            found.add(node)
            todo.extend(parents.get(node, ()))
        return found

    local_ancestors = ancestors(local)
    remote_queue = [remote]
    remote_seen = set()
    common = []
    while remote_queue:
        node = remote_queue.pop(0)
        if node in remote_seen:
            continue
        remote_seen.add(node)
        if node in local_ancestors:
            common.append(node)
        remote_queue.extend(parents.get(node, ()))
    if not common:
        raise ValueError("no merge base")
    base = common[0]
    base_ancestors = ancestors(base)
    if any(node not in base_ancestors for node in common):
        raise ValueError("ambiguous merge bases")
    return base


def is_ancestor(ancestor, descendant, parents):
    todo = [descendant]
    seen = set()
    while todo:
        node = todo.pop()
        if node == ancestor:
            return True
        if node in seen:
            continue
        seen.add(node)
        todo.extend(parents.get(node, ()))
    return False


def merge_plan(local, target, parents):
    if local == target:
        return "up-to-date", local
    if is_ancestor(local, target, parents):
        return "fast-forward", target
    if is_ancestor(target, local, parents):
        return "up-to-date", local
    return "merge", unique_merge_base(local, target, parents)


assert merge_plan("tip", "tip", {}) == ("up-to-date", "tip")
assert merge_plan("old", "new", {"new": ("old",)}) == (
    "fast-forward", "new")
assert merge_plan("new", "old", {"new": ("old",)}) == (
    "up-to-date", "new")
assert merge_plan("left", "right", {
    "left": ("base",), "right": ("base",),
}) == ("merge", "base")
try:
    merge_plan("left", "right", {
        "left": ("base-a",), "right": ("base-b",),
    })
except ValueError as exc:
    assert str(exc) == "no merge base"
else:
    raise AssertionError("unrelated histories must fail closed")

assert merge_blob("base", "local-only", "base") == "local-only"
assert merge_blob("base", "base", "remote-only") == "remote-only"
assert merge_blob("base", "same", "same") == "same"
assert unique_merge_base("local", "remote", {
    "local": ("base",), "remote": ("near",), "near": ("base",),
}) == "base"
try:
    unique_merge_base("left", "right", {
        "left": ("base-a", "base-b"), "right": ("base-a", "base-b"),
        "base-a": ("root",), "base-b": ("root",),
    })
except ValueError as exc:
    assert str(exc) == "ambiguous merge bases"
else:
    raise AssertionError("criss-cross merge bases must fail closed")
try:
    merge_blob("base", "left", "right")
except ValueError:
    pass
else:
    raise AssertionError("conflicting edits must fail closed")
assert "if slot=0 & oldoid=zeros & resetmode=0 then createmode=1" in UPD
assert "refname.refcount=branchref" in UPD
assert "EXEC GITWT --FM' objectfm 'CHECKOUT-TREE" in UPD
assert "say 'CREATED' branch newoid" in UPD
assert "if createmode=0 & resetmode=0 then do\n  drop ancestry." in UPD
# bindnative returns numeric 0/8; call sites must not compare with 'OK'.
assert "call bindnative\n if result\\='OK'" not in WT
assert WT.count("call bindnative\n if result\\=0") >= 5
# An unborn repository is header plus symbolic HEAD; the reader must accept it.
assert "rr.0<2 | rr.1\\='REF2 1'" in WT
# Preflight accepts a create only for the zero old-commit on CHECK-PULL.
assert "if foundref=0 & pullold=zeros & command='CHECK-PULL' then createmode=1" in WT
# Pull turns an empty local tip into the zero old-commit.
assert "if pullold='' then pullold=zeros" in GIT
assert "if pullold\\=zeros then do" in GIT

# --- GITFACT: post-install closure verification -----------------------
# The loose store must be complete for full and incremental activations.
assert FACT.count("call verify_closure treeoid objectfm") == 1
assert "call verify_closure treeoid objectfm\nif result\\='OK' then exit 8" in FACT
assert "if incremental then do" not in FACT
# Verify exact loose-object headers and TREE bodies, not just tree structure.
assert "'EXECIO 3 DISKR' objectfn 'GITOBJ' objectfm" in FACT
assert "word(hobj.1,2)\\=current" in FACT
assert "hobj.0\\=3" in FACT
assert "if otype\\='COMMIT' & otype\\='TREE' & otype\\='BLOB'" in FACT
assert "if datatype(osize,'W')\\=1 | osize<0 then do" in FACT
assert "if datachars\\=osize*2 then do" in FACT
# The uppercase TYPE must be compared with uppercase TREE.
assert "if otype\\='TREE' then iterate" in FACT
assert "otype\\='tree'" not in FACT
assert "length(thex)%2" not in FACT
# Every non-gitlink child is part of the closure.
assert "if modehex\\='3136303030' then do" in FACT
assert "modehex='3430303030'" not in FACT
assert "if length(modehex)=0 |" in FACT
assert "installed closure incomplete" in FACT

# --- Arbitrary-path worktree: PATH is the identity, file ID is derived -----
# The map holds the full hex path, so nested, long and multi-dot names no
# longer need a flat one-dot CMS envelope.
assert "workpathhexmax=1024" in WT
assert "workdepthmax=32" in WT
assert "workfilemax=4096" in WT
assert "treescanmax=4096" in WT
# The commit tree scan and mapped worktree share the 4,096-path cap.
assert "if ccount>treescanmax then do" in WT
assert "treefiles>workfilemax" in WT
assert "length(pathhex)>60" not in WT
assert WT.count("length(pathhex)>workpathhexmax") >= 5
assert "mapcount<0 | mapcount>workfilemax" in WT
# Recursive checkout and pull share one full-tree collector.
assert "call collecttree treeroot" in WT
assert "call collecttree oldroot" in WT
assert "call collecttree pullroot" in WT
# The recursive collector reads all entries, so an empty target is not MISSING.
assert "call readtree nodeoid,''" in WT
assert "if target='' then return 'OK'" in WT
# Adds are only paths new since the old commit, so partial maps stay partial.
assert "call pathindex 'OLD',oldcount,newpath.ni" in WT
assert "if mode='40000' then do" in WT
assert "else if mode='100644' | mode='100755' then do" in WT
# A natural 8.8 name is preferred; otherwise a stable WT###### GITF name.
assert "call allocatename cpath.ti" in WT
assert "call naturalname aah\n if result='ERROR' then return 'ERROR'" in WT
assert "left(base,3)='GIT'" in WT
assert "wordpos(base,'ACLEAN CMSCLNK CONV80 M274F5 MKEMPTY')" in WT
assert "call naturalname aah\n if result\\='ERROR'" not in WT
assert "candidate='WT'||right(synnext,6,'0')" in WT
assert "allocft='GITF'" in WT
assert "pendingfn.fai=afn & pendingft.fai=aft" in WT
# The map is rebuilt with the original hex PATH, not a decoded name.
assert "mappath.pi=cpath.ti" in WT
assert "mappath.pi=ename.ti" not in WT
# Pull is a three-way keep/update/add/remove with a text preflight.
assert "'PULL PREFLIGHT SAFE ADDED' pulladdcount 'REMOVED' pullremcount" in WT
assert "'CHANGED' pullupdcount 'MAPPED' pullkeepcount" in WT
assert "pullkeepcount=mapcount-pullremcount-pullupdcount" in WT
assert "say 'GITWT: pull path additions or removals are not supported yet'" not in WT
# Apply reserves every new name before mutating, verifies OIDs, then rolls back.
assert "addwritten=0\n pendingcount=0\n synnext=1" in WT
assert "call workoid addfn.ak,addft.ak,workfm,pulladdfin.ni,0" in WT
assert "if result\\=newoid.ni then do" in WT
assert "call eraseadditions" in WT
assert "drop restorefn. restoreft. restorefm." in WT
# Rollback falls back to the mapped name when no explicit name is supplied.
assert "if restorefn.restoreback='' then do" in WT
assert "if restorefn.restoreback\\='' then do" not in WT
assert "restorefn.restorearg=''" in WT
# An unset REXX compound variable would otherwise be written as its own name.
assert "drop updnew. updlf.\n do pi=1 to mapcount" in WT
assert "\n  updnew.pi=''\n  updlf.pi=''" in WT
# Removal flags are set by preflight and must survive the map rebuild.
assert "drop updnew. updlf. removepi." not in WT
assert "drop updpi. updo. addix. rempi. removepi." in WT
assert "if removepi.pi=1 then iterate" in WT
assert "if length(mapbase.si)\\=40" in WT
assert "GITWT: invalid worktree map entry" in WT
# Map writes recreate the file so a longer PATH raises the LRECL, and a
# failed rewrite puts the prior map back.
assert "EXECIO * DISKR GITWORK REPO' objectfm '1 (STEM SMBAK. FINIS" in WT
assert "EXECIO' smbak.0 'DISKW GITWORK REPO' objectfm" in WT
# Every line stays within the CMS 80-column source convention.
for number, line in enumerate(WT.splitlines(), 1):
    if len(line) > 80:
        raise AssertionError(f"GITWT.EXEC line {number} exceeds 80 columns")

print("M273/M274 clone/pull guards PASS")
