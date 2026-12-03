# Changelog

Newest first. Milestone detail lives in `NOTES.md`; proven-vs-pending status
lives in `STATUS.md`. This file records what landed, not proof claims.

## Unreleased

- Default transport endpoint is now the generic host proxy
  `192.168.200.1:8444` (`https_proxy.py`), not the GitHub-only bridge on
  `8443`. `GITBRIDG CONFIG` still overrides it. Verified from CMS on
  2026-12-03: `FETCH-DISCOVER` returned 222 refs (16,281 bytes) and
  `FETCH-STORE` downloaded a 6,164,969-byte, 13,232-object pack through the
  proxy in 24.25s.
- `GIT INIT` honors top-level `--FM <filemode>` (`GIT --FM B INIT [branch]`)
  while preserving `GIT INIT <filemode> [branch]`; CMS G/B verified existing
  repos report already initialized through both forms.
- `GIT CLONE` honors top-level `--FM <filemode>` (`GIT --FM B CLONE <url> ...`)
  while preserving `GIT CLONE <url> <filemode> ...`; redundant same filemode is
  accepted; conflicting filemode args are rejected. CMS verified argument
  parsing routed both forms to the same target-disk validation path.
- `GIT CLONE` prompts for repository filemode when invoked as COMMAND without
  an explicit filemode/`--FM` (host guard; interactive CMS prompt not smoke-
  tested).
- Add `+/-` bar graph to `GIT DIFF --stat` (DIFF-REV).
- Commit hooks receive args: `PRECOMMT <fm> <event>`, `POSTCOMT <fm> <event> [oid]`; `--no-verify` skips commit hooks.
- `GITIGNOR REPO` supports trailing `/` directory approximation (`NAME/` =>
  `NAME.*` for CMS flat files). CMS B: `FOO/` hid `FOO TXT B` from
  `STATUS --SHORT --untracked-files=B`.
- Fix `GIT FETCH --all/--prune` remote-list parsing: parse remote name from
  `GITREMOT` list output (name+URL line) instead of validating the whole line.
  CMS B (2026-12-01, bridge, octocat/Hello-World depth 1, master): `FETCH`,
  `FETCH --prune`, and `FETCH --all` (single remote) completed RC 0 in
  35-70s. Multi-remote mixed-success and push M321 items still host-proven.
- Add minimal CMS-native commit hooks on `COMMIT-STAGED-REF`: `PRECOMMT EXEC
  <fm>` runs before commit creation (non-zero aborts, RC propagated),
  `POSTCOMT EXEC <fm>` runs after CAS PASS (failure reported, commit kept).
  CMS B verified pre-commit block (RC 12, HEAD unchanged) and post-commit run.
  Hooks also wired to merge, merge --continue, cherry-pick, revert, pull-
  merge/automerge, and COMMIT-STAGED (pre-commit). Rebase/stash-pop flow
  through cherry-pick.
- Fix packed-only worktree materialization after `GIT REPACK -d`: `GITWT`
  `readloose` now fills its chunk buffers from `PACK-READ` instead of leaving
  them empty, `writework` erases an existing workfile before `DISKW` so a
  fixed-length (FTP/XEDIT fixed-80) file cannot pad framed records with EBCDIC
  blanks, `IMPORT-OBJECT` falls back to `PACK-READ` when the native store lacks
  a packed object, and `GITUPD requirecommit` tolerates extra CMS message lines
  before the `OID`/`TYPE` records. CMS B: after `REPACK -d`, `GIT COMMIT`
  imported the packed parent (`IMPORTED COMMIT 210 ...`), and
  `RESET --hard` reverted and re-applied packed blobs with matching workfile
  OIDs, including a fixed-80 uploaded file.
- Make `GIT REPACK` incremental by default: it packs only reachable objects
  that still have a loose copy into a new pack and leaves existing packs and
  their registry entries untouched. `-a` now packs the full reachable closure;
  `-d` removes redundant loose copies of newly packed objects, and with `-a`
  also removes superseded packs. CMS B verified 8 reachable objects with 3
  loose packed into `PACK0002` while `PACK0001` remained, `-a LIMIT=1`
  enumerated all 8, and an empty incremental run reported no loose reachable
  objects.
- Add narrow `GITIGNOR REPO` support for untracked STATUS scan: comments, literal names, `*`/`?` globs, and `!` negation. CMS B verified ignored `B.TXT` suppressed in `STATUS --SHORT --untracked-files=B`.
- Extend `GIT FSCK`: validate compact IDX record format/count/offsets; run
  native `GITFIN IDXCHECK` to PACK-READ-verify index entries when OIDX exists
  and time budget allows (CMS A: S4PACK 8/8 PASS). Add native `GITFIN REACH`
  for loose+OIDX-backed packed reachability, dangling-loose, and
  dangling-packed reporting; GIT.EXEC FSCK uses 50s/60s budgets (CMS G: RC 0,
  116.31s, 384 reachable, 1241 dangling loose, 7 dangling packed, 17 refs,
  26 packs). FSCK auto-generates missing compact OIDX when budget allows; REACH still limited if OIDX missing and budget exceeded.
- Fix packed-only ancestor reads for revision DIFF and BLAME: `readloose`
  parses the FULL flag as arg(2), `readrestoreblob` reads packed blobs through
  `readloose`, and VERIFY-OBJECT scans in `GITWT`/`GITVREF`/`GIT.EXEC` tolerate
  extra CMS message lines. CMS B scratch repo with no loose GITOBJs verified
  `BLAME` and revision `DIFF` RC 0.
- Qualify successful modify-only `REVERT` (2.32s) and multi-commit
  non-interactive `REBASE` replay (2 commits, 6.24s) on CMS B disposable
  scratch repo with clean status/log/refs/workfiles. Fix REBASE target blockers:
  `GITWT` `writerebasestate` rejected valid state, and `GIT.EXEC` omitted the
  required reset-to-upstream before cherry-pick replay.
- Add M327 deepening: `GIT FETCH-PACK` and `GIT PULL` accept
  `DEPTH n`/`--unshallow`, replace the shallow sidecar through numbered
  backups, answer the server's shallow announcement with the required
  second `done`, and index the deepened pack. A CMS fetch of
  `octocat/Hello-World` grew from 3 objects at depth 1 to 7 objects at
  depth 2, with both ancestors readable through `PACK-VERIFY`.
- Add M326 packed-ancestor LOG: `GITVREF` reads commits, trees, and blobs from
  raw PACKs through `PACK-READ`/`PACK-VERIFY` before classifying a shallow
  boundary. `GIT PACK-INDEX` writes only `IDX1`/`IDX` records, and `GIT FSCK`
  validates `GITSHAL REPO` plus every compact index count. CMS B verified cold
  LOG in 17.67s and FSCK in 42.29s.
- Add M325 compact raw-PACK index and cold read path: `GIT PACK-INDEX` writes
  `<pack> OIDX`, and `GITFIN INDEX`/`CAT` read OIDs directly from raw PACKs
  including OFS deltas. `PACK-READ` uses the cold path without a legacy stage
  registry. CMS B verified a 224-object index and cold reads under 120s.
- Add M324 persisted shallow roots: `GITPOST` captures upload-pack `shallow`
  OIDs into `GITSHAL REPO`; `GIT SHALLOW-SET`/`SHALLOW-LIST` write and inspect
  the sidecar; LOG reports the recorded root and fails closed when a missing
  parent is not recorded. Legacy repositories without the sidecar keep the
  inferred boundary.
- Fix three CMS-target defects in M319: inherit the mapped workfile filemode
  for new files during hard reset, report unavailable reset target commits,
  and expose `objectfm` through `resolvestart` so branch-name revision
  resolution works. Target reset, fail-closed revert, and rebase no-op/no-state
  paths were exercised on G with full ref/map/workfile backups and restore.
- Fix four CMS-target defects in M317/M319/M320: accept resolved OIDs for LOG
  format commands, compare subject bytes numerically under EBCDIC, parse
  padded LISTFILE filemodes and short PACK names, add the missing `validref`
  PROCEDURE, grow the FSCK body buffer on demand, and report unreadable BLAME
  ancestors. Target FSCK passes on G and B; LOG formats and revision DIFF pass
  on G; BLAME passes on B.
- Add M322 CI split: five independent source/worktree/Python/docs/native jobs
  feed the existing `staging` aggregate. Add a reference-Git STATUS porcelain
  differential covering staged, unstaged, deleted, added, clean, and pathspec
  states. Every prior workflow command remains scheduled.
- Add M321 transport parity: push force-with-lease, remote branch/tag deletion,
  current-branch fetch from one or all remotes, and stale tracking-ref prune.
  Updates require exact ref acceptance and local REF2 CAS. Expand credential
  and bridge trust-boundary guidance in `SECURITY.md` and `CONTRIBUTING.md`.
- Add M320 `GIT FSCK`: native loose-object and raw-PACK rehashing plus REF2 target
  verification, with retained unique inventory files. Add measured full-history
  block usage and a split raw-PACK design in `docs/M320-OBJECT-STORE.md`.
- Add M319 history editing: `RESET --hard`, single-parent `REVERT`, bounded
  first-parent `BLAME`, and non-interactive 1–16 commit `REBASE` with durable
  abort state and reset-based rollback.
- Add M318 revision DIFF and `--stat`: authenticated loose-tree comparison,
  `HEAD~N` resolution, name/content/mode output, bounded LCS statistics, and
  binary/oversize markers without reading the worktree.
- Add M317 LOG formats: `--oneline`, `--graph`, combined mode, bare `-N`, and
  option-order-independent parsing over verified loose history.
- Add M315/M316 native fast paths: 64 KiB streaming HTTP PACK writes,
  direct verified PACK-to-loose-object import, and native first checkout.
  Pull/clone bypass stage/index/activation on the direct-import path.
  Target phases measure 9.04s fetch, 21.35s clean import, and 12.99s
  checkout for 224 objects / 209 files. Final clean one-shot clone completes
  in 45.83s; issue #256 is closed.
- Add M312–M314: raise the mapped-worktree cap from 50 to 4,096, add exact
  framed workfiles for UTF-8/binary data and long lines, stream/coalesce blob
  conversion, and reserve runtime command stems so cloned `src/GIT*.EXEC`
  files cannot shadow G. A clean B clone completed with 224 objects and 209
  files; checkout dropped from 791.90s to 94.93s. Exact sample OIDs and
  `SHOW-REF` pass. The full path remains 195.68s, tracked as defect #256.
- Add M311: clone now sends the protocol-v0 `deepen 1` request when
  `HAVE` is empty. The inverted condition previously fetched full
  history: the target `main` pack fell from 11,960 objects / 3.99 MB /
  62.34s to 224 objects / 1.09 MB / 17.44s. Import took 36.23s.
  `GITFACT` closure verification now reads exact headers for all objects
  and only TREE bodies for graph traversal, eliminating duplicate blob
  scans; target activation readback fell from a >300s timeout to 42.43s.
- Add M310: `GIT LOG` stops at the depth-1 shallow boundary instead of
  failing. When the next first-parent commit is absent from the loose
  store and every registered pack, the verified commits are printed with
  `LOG SHALLOW BOUNDARY <oid>` and RC 0; a missing start commit or a
  packed-only ancestor still fails closed. CMS-proven on G (`-n 16` now
  returns 15 nodes and RC 0) and B. The 33-command e2e gate now passes
  33/33 with zero defects; slowest command 44.8s.
- Add a manual 33-command CMS end-to-end gate (`scripts/e2e_cms.py`) that times every guest command, treats over-120-second runs as defects, and files or updates GitHub issues. First run: no command over 120s, slowest 24.68s; only the known missing-object LOG failure remains (issue #215). Three earlier target defects were documented as issues #253–#255 and closed as resolved.
- CMS target sync and M307–M309 qualification: all 12 current runtime EXECs
  were deployed to G and hash-verified. Target testing on disposable `0601 B`
  proved `COMMIT-INFO`, content diff, stash save/pop, and single-parent replay,
  and exposed three real defects now fixed: content-diff ceiling initialization,
  `ADD -u`/`workoid`/`COMMIT-TREE` filemode propagation and loop-index reuse,
  and non-truncating workfile restore. Host guards were updated accordingly.
- Add M309 bounded record-level content output to `GIT DIFF`. Without
  `--name-only`, changed paths report old/new blob OIDs and LCS-aligned `-`/`+`
  CMS records; `--cached`/`--staged` covers the index and the default covers
  the worktree. Inputs over the M303 record/cell ceilings report `DIFF TOO
  LARGE` and are not decoded. Name-only output and the 16-pathspec limit stay
  unchanged. Adds `tests/test-m309-content-diff.py` and a workflow gate.
  Host-proven only.
- Add M308 `GIT STASH [-m message]` and `GIT STASH POP`. Save stages tracked
  workfiles, creates a single-parent snapshot commit without moving the branch,
  records its OID in a strictly validated `GITSTASH REPO` sidecar, then restores
  workfiles from HEAD and resets the index. Pop replays the snapshot through
  `CHERRY-PICK` and clears the sidecar only after a successful update. Narrow
  scope: one slot, at most 16 mapped paths, no untracked files, staged
  additions, deletions, or structural changes. Adds
  `tests/test-m308-stash.py` and a workflow gate. Host-proven only.
- Add M307 single-parent `GIT CHERRY-PICK <commit-id> [-m message]`. A verified
  `COMMIT-INFO` reader rejects root and merge commits; the M301–M305 three-way
  merge stack replays clean content changes onto the current branch, builds a
  commit with the old tip as its only parent, and applies it through
  `GITUPD MERGE-HEAD`. Conflicts, add/add, delete/modify, path additions,
  removals, and mode changes fail closed. Adds `CHERRY-PICK-STACK` in `GITWT`,
  `tests/test-m307-cherry-pick.py`, and a workflow gate. Host-proven only.
- Add M306 multi-minidisk repository support: runtime/support files stay on G,
  while `GIT --FM <letter>` selects repository metadata, refs, objects, packs,
  worktree map, and workfiles. Clone requires an explicit filemode and validates
  disk capacity plus an empty repository namespace. Add optional clone branch
  selection and qualify real bridge clone/up-to-date/incremental pull on a
  provisioned `0601 B` minidisk.
- Update historical M156–M171 host guards to require repository-filemode
  dispatch through `--FM`.
- Add M305 structural merge support: one-sided path additions/removals and
  `100644`↔`100755` mode changes now stage through the persistent merge
  lifecycle, with rollback/abort and two-parent continuation. A `GITMODE` sidecar
  preserves staged executable-bit changes without changing the worktree-map
  format. Add/add and delete/modify conflicts remain fail-closed. Adds
  `tests/test-m305-structural-merge.py` and a workflow gate.
- Add M304 fetched-tip merge orchestration for `GIT PULL`: divergent verified
  tips route through the M303 conflict stack. Real conflicts persist for
  `GIT MERGE --continue`/`--abort` while the remote-tracking ref advances and
  the local branch stays unchanged; clean record-level auto-merges continue to
  a two-parent commit. Adds `tests/test-m304-pull-conflicts.py` and a workflow
  gate.
- Add M303 bounded record-level three-way merge: LCS-derived edit hunks
  auto-merge non-overlapping replacements, insertions, deletions, and adjacent
  record edits; overlapping hunks produce localized conflict blocks. Auto-merged
  paths stay staged under the existing merge state until `--continue`. Inputs
  over 2,048 records or 65,536 LCS cells fall back to whole-file markers.
  Conflict detection now keys on `<<<<<<< HEAD`, so ordinary `===========`
  records are not false conflicts. Adds `tests/test-m303-record-merge.py` and a
  workflow gate.
- Add M302 persistent merge conflicts: whole-file conflict markers,
  `GITMERG MERGE G` state, `UU` status, `GIT MERGE --abort`, and
  resolve/stage/`GIT MERGE --continue` with a two-parent commit. Rollback
  rewrites now truncate fixed-80 targets before restoring shorter content.
  Adds `tests/test-m302-merge-conflicts.py` and a workflow gate. CMS validation
  details and the post-test restore are recorded in `NOTES.md`.
- Add M301 `GIT MERGE <branch>` for local fast-forward and non-conflicting
  whole-blob merges without a remote fetch. Reuses M300 merge-base,
  preflight, two-parent commit, ref CAS, and worktree apply; adds
  `GITUPD MERGE-HEAD` labeling, queued stack-based long-command primitives,
  and host source/model guards. CMS validation details and the post-test
  restore are recorded in `NOTES.md`.
- Add canonical state stack: `STATUS.md`, `ROADMAP.md`, `docs/INDEX.md`,
  `CHANGELOG.md`, and a state-precedence block in `AGENTS.md`.
- Mark `docs/CURRENT_STATE.md` as history with an M300 header.
- Tests: realign three host guards that still encoded pre-M297/M299/M300
  source: M166 (`newoid`), M260 (object-disk application via `GITOBJ`), and
  M294 (loose TAG importer). `native-stage.yml` is green again.
- Fix revision peeling to expose `objectfm` into its private REXX variable
  pool; host guard added. Native-stage CI passed on `3fd30de` and the follow-up
  docs/stress-runner commit `316bd7a`.
- Deploy 20 then-current-main/runtime EXEC sources to CMS `GIT600 G` after
  hash-verifying staged A files and preserving the previous G sources as
  `M300BK`; VMARC archive created for backup. Item-1 read-only CMS checks
  passed 15/16; deeper history stops at missing object (issue #215).

## M300 — bounded non-fast-forward merge

- Packed-object ancestry reads and bounded unique merge-base selection.
- Two-parent merge for non-conflicting whole-blob changes on existing mapped
  paths with unchanged modes.
- Rejects same-path conflicts, path additions/removals, mode changes, unmapped
  changes, ambiguous bases, and empty tree merges.
- Host CI green; CMS synthetic fixture passed merge-base, preflight,
  two-parent merge commit, compare-and-swap ref update, pull apply, and clean
  status. Full network `GIT PULL` qualification remains pending.

## M299 — verified pack reader and real GC

- `GIT GC` / `GIT REPACK` verify packs, import to retained stages, build
  indexes, readback-verify, and register in `GITPACKS`.
- Packed-object fallback for reads; `--prune=now` and `REPACK -d` remove
  superseded artifacts only after replacement verification.

## M298 — opt-in untracked status

- `GIT STATUS --untracked-files=<FM>` scans one CMS filemode via `LISTFILE`.

## M297 — annotated commit tags

- `GIT TAG -a|--annotate` creates tag objects; peeling and verification follow
  nested tags up to a bound.

## M296 — pathspec expansion

- Bracket expressions and directory-prefix matching across ADD/STATUS/RESET/
  RESTORE/DIFF.

## M295 — compact tracked source set

- Tracked `src/` reduced to 30 paths; deferred EXECs retained in
  `RUNTIME_MODULES.json` and restorable.

## M292–M294 — source consolidation

- Inlined legacy branch fallback, credential handler, and loose-object importer;
  originals archived byte-for-byte.
