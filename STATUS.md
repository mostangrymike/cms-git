# Status

**Canonical current-state file for `cms-git`.** If any other document
disagrees with this page, this page wins. Last updated 2026-12-01.

## Right now

| Field | Value |
|---|---|
| Branch | `main` |
| Latest milestone | **M329** — packed-only ancestor reads for DIFF/BLAME |
| Latest commit | `169758d Add minimal PRECOMMT/POSTCOMT commit hooks` |
| Build | GITFIN MODULE rebuilt on CMS (A/G) with IDXCHECK+REACH; GITWCHK unchanged; GITWT/GITVREF/GITUPD/GIT EXEC runtime updated on G |
| Host CI | Actions pass through `46485172812` (d7ee70c); later commits pending verification |
| CMS target | LOG/DIFF/FSCK/BLAME/RESET--hard/REVERT/REBASE qualified on G or B per NOTES; M329 packed-only BLAME+revision DIFF verified on CMS B scratch; 2026-12-01 packed-only commit/reset after REPACK -d verified on CMS B; hooks/--FM INIT/CLONE smoke-verified on CMS; M321 transport target-proof pending |

## What is proven

- Native read-only Git operations (log/show/tree/path/blob) over sealed CMS
  generations: M46–M50 are **actual z/VM CMS target-proven**.
- Read/write porcelain through M292–M299 (branch/tag/status/add/diff/reset/
  restore, annotated tags, opt-in untracked status, verified pack reads, GC)
  is **host-CI-proven**; per-milestone CMS target proof is recorded in
  `NOTES.md` where it exists.
- Pull/clone via shallow fetch: M273/M274 passed on a real CMS target
  (2026-11-10).
- Push: M281 host-proven path.
- M300 merge core (bounded merge-base, non-conflicting whole-blob merge,
  two-parent commit, ref CAS, worktree apply): **host-CI-proven and CMS-tested**
  with a synthetic root and two mapped disjoint changes. Full network
  `GIT PULL` integration and disposable-G1 qualification remain pending.
- M301 adds local `GIT MERGE <branch>`: fast-forward, already-contained, and
  non-conflicting whole-blob merge without a remote fetch. Host syntax,
  source, archive, workflow, and merge-model gates pass. On 2026-11-26 a real
  CMS synthetic two-branch merge produced `868157275B4ADFFBDA05C1E22CEDBF8544A49F34`
  with two parents, applied both disjoint file changes, left clean status, and
  restored every runtime/ref/workfile backup byte-for-byte afterward.
- M302 adds persistent same-path conflict markers, `GITMERG MERGE G` state,
  `UU` status, `GIT MERGE --abort`, and resolve/stage/`GIT MERGE --continue`.
  A real CMS fixture produced two-parent commit
  `960881F4B77E7F40D07267061B078D66024ED89E`, cleared merge state, and verified
  abort restored the pre-merge local branch with clean status. Merge state and
  temp files are excluded from untracked scans.
- M303 adds bounded record-level three-way merge. Non-overlapping and adjacent
  record edits auto-merge; overlapping edit hunks get localized markers and
  stay staged until `--continue`. Real CMS fixtures produced two-parent commits
  `A80FBAAD66102F6E7FED9400796985C394475BE9` (separated edits),
  `474898F10AF9EC338456CDAE0994B13AC563128E` (adjacent edits), and
  `8F32B092A355C640F0BA9897B202959EA50C108C` (resolved overlap), then restored
  every runtime/ref/workfile backup and left `main` clean.
- M304 routes divergent fetched tips through the M303 conflict stack. Real
  conflicts persist with `UU` while the remote-tracking ref advances and the
  local branch stays unchanged; abort restores the local tip/worktree and keeps
  the tracking ref. Clean record-level pulls auto-continue to a two-parent
  commit. A CMS synthetic-fetch fixture produced merge commit
  `5E5645DE2B5BA00A89088060737A509B04D144D1`, then restored every M301BK target
  and the original `GITFPACK` byte-for-byte.
- M305 adds one-sided path additions/removals and `100644`↔`100755` merge
  changes. `GITMODE REPO G` preserves staged modes without changing `GITWORK`;
  structural-only pulls auto-continue, while conflicts remain abortable.
  Add/add and delete/modify conflicts fail closed. CMS fixtures produced pure
  mode merge `9F700C5C54E9AF5C99F40AAB1C2BDA4B3A2A2B71` and structural merge
  `CD2B4DB6AF4022F6193D28D98D7A62406D605B17`; both merge trees and the final
  restored state were verified.
- M325 adds `GIT PACK-INDEX`, a compact OID-to-PACK `<pack> OIDX`, and a raw
  PACK `PACK-READ` path through `GITFIN INDEX`/`CAT`. On CMS B, 224 objects
  indexed in 16.08s into 234 records / 5 blocks; cold reads of an ordinary
  object took 2.49s and an OFS delta 39.6s, both under 120s.
- M327 adds `DEPTH n`/`--unshallow` to `GIT FETCH-PACK` and `GIT PULL`.
  `GITPOST` now answers a server shallow announcement with the required second
  `done`, accepts a shallow pkt-line without a trailing LF, and replaces the
  `GITSHAL REPO` sidecar through numbered `GITSHAL Bnn` backups. On CMS B,
  `octocat/Hello-World` fetched 3 objects at depth 1 and 7 objects at depth 2;
  the depth-2 pack exposed both ancestors through `PACK-VERIFY`. A 1.09 MB deep-pack receive on `cms-git-push-test` completed after a host
  bridge drain fix (close-with-unread-data RST); full `--unshallow` remains
  unproven on CMS because direct import expands objects loose and large repos
  exceed practical disk/time limits.
- M326 makes LOG follow packed ancestors through `GIT PACK-READ` and adds
  `GIT PACK-VERIFY` for hash-only packed tree/blob closure checks. `PACK-INDEX`
  now writes only `IDX1`/`IDX` records. `GIT FSCK` validates `GITSHAL REPO`
  and compares every compact index count with its PACK. On CMS B, a 3-commit
  fixture with eight packed-only objects logged in 17.67s with the same three
  subjects as the loose run; FSCK passed in 42.29s with
  `FSCK SHALLOW ROOTS 1` and `FSCK INDEX PULLNX01 224`. A 2026-11-30 packed-only
  B scratch verified revision DIFF and BLAME over objects with no loose GITOBJ
  copies; see NOTES M329.
- `GIT REPACK` is incremental by default: it packs only reachable loose
  objects and leaves existing packs registered. On 2026-12-01 CMS B verified
  8 reachable objects with 3 loose packed into `PACK0002` while `PACK0001`
  remained; `-a LIMIT=1` enumerated all 8 and an empty incremental run
  reported no loose reachable objects.
- Packed-only objects now survive ordinary writes. `GITWT readloose` builds
  chunk buffers from `PACK-READ`, `writework` replaces the workfile before
  `DISKW`, `IMPORT-OBJECT` reads a packed parent through `PACK-READ`, and
  `GITUPD requirecommit` scans past CMS message lines. On 2026-12-01 CMS B
  `GIT COMMIT` succeeded after `REPACK -d` removed the parent's loose copy,
  and `RESET --hard` moved packed blobs in both directions with matching
  `HASH-WORKFILE` OIDs, including a fixed-80 uploaded workfile.
- M324 persists upload-pack `shallow` roots in `GITSHAL REPO` via `GITPOST`
  and `GIT SHALLOW-SET`; `GITVREF` reports the recorded root and fails closed
  for an unrecorded missing parent. CMS B verified boundary `BE43A71F...` and
  `LOG MISSING PARENT NOT MARKED SHALLOW` for a wrong sidecar, then restored.
- On 2026-11-29 CMS target runs qualified `RESET --hard` on G (7.17s to
  `HEAD~1`, 7.19s back), `REVERT` fail-closed on structural changes, and
  `REBASE` no-op plus no-state `--abort`. Refs, map, and all mapped workfiles
  on G and B were restored from `M323BK` backups afterward.
- On 2026-11-30 CMS B qualified successful modify-only `REVERT` (2.32s) and
  multi-commit non-interactive `REBASE` replay (2 commits, 6.24s) on a
  disposable scratch repo; status clean, log/refs/workfiles verified, then B
  scratch artifacts erased. Fixes: `GITWT` `writerebasestate` accepted only
  empty rebase state; `GIT.EXEC` rebase missed reset-to-upstream before
  cherry-pick replay.
- On 2026-11-29 CMS target runs qualified M317 `LOG --oneline`, `--graph`,
  and combined mode (fastest 26.76s), M318 `DIFF`/`--stat`/`--name-only`
  (6.27–6.64s), M320 `FSCK` on G (1,624 loose objects, 26 PACKs, 17 refs,
  63.90s) and B (224 objects, one PACK, two refs, 41.52s), and M319 `BLAME`
  on B with an explicit shallow boundary. Target runs exposed and fixed four
  host-invisible defects documented in `NOTES.md`.
- M322 splits the workflow into five independent jobs behind `staging` and
  adds a reference-Git STATUS porcelain differential. All prior commands remain.
- M321 adds force-with-lease, remote branch/tag deletion, one/all-remote fetch,
  tracking-ref prune, exact ref acceptance, and expanded credential guidance.
- M320 adds native loose/PACK rehashing and REF2 checks through `GIT FSCK`.
  `docs/M320-OBJECT-STORE.md` measures 14,204 reachable objects: 288,404 loose
  4 KiB blocks versus 1,431 raw-PACK blocks.
- M319 adds bounded `RESET --hard`, `REVERT`, `BLAME`, and non-interactive
  `REBASE` with durable abort state and rollback.
- M318 adds revision-to-revision DIFF, `HEAD~N`, and bounded LCS `--stat`.
- M317 adds `LOG --oneline`, `--graph`, combined mode, and bare `-N`.
- M315 streams HTTP into PACK records with 64 KiB reads and adds
  `GITFIN`, a native verified PACK-to-loose-object importer. Pull/clone
  bypass stage/index/activation on this path. Target fetch is 9.04s;
  clean 224-object import is 21.35s. M316 adds `GITWCHK`, a native first
  checkout that writes the existing GITWORK map and framed workfiles in
  12.99s for 209 files. Final clean one-shot clone completed in 45.83s with
  all 224 objects and 209 files; issue #256 is closed.
- M314 prevents cloned workfiles from shadowing runtime commands. Natural
  names beginning `GIT` and the reserved support stems are allocated as
  synthetic `WT###### GITF` files. B no longer contains `GIT EXEC B` or
  `GITWT EXEC B`; `GIT --FM B SHOW-REF` resolves `main` correctly.
- M312 raises the mapped-worktree cap from 50 to 4,096, matching the
  existing tree-scan bound. M313 adds lossless framed variable records
  for UTF-8/binary bytes and lines longer than CMS LRECL 80, reads loose
  objects directly instead of spawning `PACK-READ`, coalesces object DATA
  into 2 KiB chunks, and converts blobs as a stream. A clean B clone now
  completes with all 224 objects and 209 files. M316 reduces first checkout
  from 94.93s to 12.99s.
- M311 fixes clone's shallow request. `GITPOST` now emits `deepen 1` when
  `HAVE` is empty; the previous inverted test silently fetched full
  history. On B, the same `main` fetch dropped from 11,960 objects /
  3,988,066 bytes / 62.34s to 224 objects / 1,086,006 bytes / 17.44s.
  Import completed in 36.23s. `GITFACT` closure verification now checks
  exact headers for every object and reads only TREE bodies, relying on
  the preceding authenticated batch install instead of re-scanning every
  blob; activation readback dropped from a >300s timeout to 42.43s.
- M310 makes `GIT LOG` stop cleanly at the depth-1 shallow boundary. When
  the next first-parent commit is absent from both the loose store and
  every registered M299 pack, the verified commits are emitted, followed by
  `LOG SHALLOW BOUNDARY <oid>`, with RC 0 instead of `LOG COMMIT NOT FOUND`.
  A missing start commit, a malformed object, or a packed-only ancestor
  still fails closed. CMS target: `GIT LOG -n 16` on G returned 15 nodes and
  boundary `0E5E3F27C6DC187EBBB7E3B254B4714D762ABE41` (the absent parent is
  `C30F39A6D18F73728807829110FE963CE2BA3978`); `-n 15` emitted no boundary
  line; B's two-commit root history emitted none. `GIT SHOW HEAD` was
  unchanged.
- M309 extends `GIT DIFF` with bounded record-level content output. Without
  `--name-only`, each changed path reports its old/new blob OIDs and LCS-aligned
  `-`/`+` records; `--cached`/`--staged` diffs index against HEAD, while the
  default diffs worktree against the index. Oversized inputs report
  `DIFF TOO LARGE` instead of consuming unbounded memory. Name-only output and
  the 16-pathspec limit are unchanged. Host source/guard/fixture, archive,
  workflow, and 80-column gates pass, as does GitHub Actions run `46085843196`.
  CMS target proof passed on disposable `0601 B`: `GIT --FM B DIFF` emitted
  `DIFF + 2 M309 target probe` for a one-line insertion, and name-only stayed
  unchanged.
- M308 adds `GIT STASH [-m message]` and `GIT STASH POP`. Save verifies the
  change set, stages tracked workfiles with `ADD -u`, builds a single-parent
  snapshot commit with `COMMIT-STAGED`, persists its OID in a `GITSTASH` sidecar,
  then restores workfiles from HEAD and resets the index. Pop replays the
  snapshot through the verified `CHERRY-PICK` path and clears the sidecar only
  on success. Host source/guard, archive, workflow, Regina syntax, and
  80-column gates pass, as does GitHub Actions run `46083724085`. CMS target
  proof passed on `0601 B`: save `ED2D9A56CB67B5D83B89C27A15CF89CD42B9D749`
  left the worktree clean; pop created single-parent commit
  `3CBE3F8FC20FA3BCC60927D918252F86CDFE1243` and cleared the sidecar.
- M307 adds `GIT CHERRY-PICK <commit-id> [-m message]`. It resolves the picked
  commit through the verified `COMMIT-INFO` reader, requires exactly one parent,
  and replays its changes onto the current branch with the M301–M305 three-way
  merge machinery. The resulting commit has one parent (the previous branch
  tip) and is applied through `GITUPD MERGE-HEAD`, which verifies the branch,
  ancestry, clean worktree, ref CAS, and worktree apply. Host source/guard,
  archive, workflow, Regina syntax, and 80-column gates pass, as does GitHub
  Actions run `46082118223`. CMS target proof passed on `0601 B`: the
  verified `COMMIT-INFO` reader and `CHERRY-PICK` single-parent replay ran on
  the guest (pop produced the one-parent commit above).
- M306 keeps runtime/support files on G and selects each repository disk with
  `GIT --FM <letter>`. Clone requires an explicit filemode and rejects non-empty
  repository namespaces. A provisioned `0601 B` completed real bridge clone,
  up-to-date pull, and incremental fast-forward pull from
  `6E354455B83425BBB2DD47DC064EDB331CB8414B` to
  `1389184747E98D28616EBC0516D86BA677898A9A`; the new workfile landed on B,
  status stayed clean, and legacy G repository hashes were unchanged.
- CMS runtime source deployed on `GIT600 G` on 2026-11-27; all 12 runtime
  EXECs were promoted from verified A staging files and hash-matched current
  `main`. M310 replaced `GITVREF.EXEC` on 2026-11-28 with blob
  `14703B6763755DE79783DC3CA5D866F54A58247E`. M311 replaced `GITPOST.EXEC`
  (`B7FE3D19972E0D704C3ED80FA1D37794E3A7B9C3`) and `GITFACT.EXEC`
  (`0880839652AB0E5E05F72FD155384B9E670E8372`) after A-staging hash checks.
  M312/M313 replaced `GITWT.EXEC` (`EFBA26D7C74A308D2087D4D83F391328DE649F94`)
  and `GIT.EXEC` (`80284BF7B4030130B04F17AFE220FC14CA60F3C3`) for full-tree
  checkout. M315/M316 deployed `GITPOST.EXEC`
  (`B516CBD0D62B2A82DED2790D0E3AC2C7F4B7C16B`), `GITFFAST.EXEC`
  (`C6DFC162AD7B908E5CCF6E258624AAB711BB3B81`), and native MODULEs `GITFIN`
  and `GITWCHK`. The existing `GIT LEVEL M176` output is a native-generation
  marker, not the whole-client source revision.
- Item-1 read-only user-command stress: 15/16 passed on the 2026-11-16 runtime.
  `GIT LOG -n 16` stopped at missing object `C30F39A6`; M310 fixes that
  boundary behavior (issue #215 retains the deep-history gap). No command
  exceeded 120 seconds; slowest CMS-reported timing was about 23.4s.

- A 33-command CMS end-to-end gate (`scripts/e2e_cms.py`) passed 33/33 on
  2026-11-28 after M311: read-only G suite plus disposable-B write suite,
  slowest command 47.7s (`GIT LOG -n 16`), none over 120 seconds, zero defect
  records. B's refs/map/workfiles were restored; M311 scratch artifacts remain.
- 2026-12-01: packed-only objects usable after `REPACK -d` (readloose chunk
  fill, writework erase-before-DISKW for fixed-length CMS files, IMPORT-OBJECT
  PACK-READ fallback, requirecommit line scan). CMS B: commit/reset --hard over
  packed blobs succeeded with matching HASH-WORKFILE OIDs, including fixed-80
  upload. `GIT INIT/CLONE --FM` forms smoke-verified on CMS. Minimal commit
  hooks (`PRECOMMT`/`POSTCOMT` EXEC) verified on CMS B: pre-commit RC 12 aborted
  commit, HEAD unchanged; post-commit ran after CAS PASS. Coverage now includes
  COMMIT-STAGED, merge/merge --continue/cherry-pick/revert, pull-merge/automerge;
  rebase/stash-pop covered via cherry-pick. M321 fetch: `FETCH`, `FETCH --prune`,
  `FETCH --all` (single remote) RC 0 on CMS B via bridge (octocat/Hello-World
  depth 1, 35-70s); fixed remote-list name parsing. Push force-with-lease/delete
  and multi-remote mixed-success remain host-proven only.
- 2026-12-03: transport endpoint default moved to the generic host proxy
  `192.168.200.1:8444` (`cms-tooling/https_proxy.py`), which accepts
  origin-form requests and POST bodies. CMS G ran `FETCH-DISCOVER` (222 refs,
  16,281 bytes) and `FETCH-STORE` (6,164,969-byte pack, 13,232 objects,
  24.25s) through the proxy. The GitHub-only bridge on `8443` remains as an
  override. `--forward-authorization` is required for authenticated push.

## What is not proven

- M321 transport commands remain host/CI-proven; no networked CMS target run
  has qualified them.
- M319 `BLAME` on G is fail-closed with `GITWT: blame cannot read ancestor path`
  when an ancestor blob is packed-only; a full loose-history path was not
  available on that disk. M216 native TLS and encrypted credentials remain a
  documented gap.
- Host/CI success is **not** CMS target proof. Do not describe a milestone as
  target-proven unless a real CMS run is recorded.
- M312/M313 are narrow: the framed representation preserves exact Git bytes
  but wide/raw CMS workfiles display frame bytes rather than ordinary text.
  Target round-trip hashes match `9E777247A92138D514B01D18303B20464A59E345`
  (`M13O_NATIVE_INTERFACE.md`) and `C541B49C71A6384D2B7EEFC448360959CD39EC59`
  (`NOTES.md`). The final clean one-shot clone completed in 45.83s, below the
  120-second threshold. B holds the requested `main` clone; no cleanup was
  performed after the run.
- FSCK on CMS G (2026-11-30): RC 0, 116.31s, 384 reachable, 1241 dangling loose, 7 dangling packed, 1624 loose verified, 26 packs, 0 shallow roots, 17 refs. Native `GITFIN REACH` traverses loose + OIDX-backed packed objects with 50s budget; dangling loose/packed reported when complete.
- M324 removes inferred-boundary truncation where `GITSHAL REPO` exists, but
  legacy repositories without the sidecar still use the M310 inference.
  M329 fixes packed-only ancestor reads for revision DIFF and BLAME: readloose
  accepts the FULL flag as arg(2), readrestoreblob reads packed blobs, and
  VERIFY-OBJECT scans tolerate extra CMS message lines. CMS B scratch verified
  packed-only BLAME and revision DIFF RC 0. M327 implements deepen/unshallow
  request and sidecar refresh; fetched packs are still expanded loose, so full
  unshallow is limited by loose-store disk/time on large repositories.
- Full-history measurement blocked: `M273P021 PACK A` on A is corrupted
  (PIPE premature EOF; PACKCHECK `FAST PACK SIZE/HEX FAIL`); no backup copy found.
- M309 is narrow: CMS text records only, bounded by the existing M303 ceilings
  (2,048 records and 65,536 LCS cells per side). It emits ordered line markers
  rather than Git-style unified hunk headers or context lines, and ignores
  final-newline-only differences. Binary or oversized paths are reported, not
  decoded heuristically.
- M308 is narrow: one stash slot, at most 16 mapped paths, tracked workfiles
  only. Untracked files, staged additions, deleted workfiles, and structural
  changes are rejected before anything is written. Save stores the worktree
  version of each tracked path (an unstaged edit over a staged edit replaces
  the staged version), and pop always creates a commit on the current branch
  rather than restoring the index without a commit. If a post-snapshot cleanup
  step fails, the snapshot is durable in the sidecar and the command reports a
  partial save.
- M307 is narrow: it rejects root commits, merge commits, picks of the current
  tip, an in-progress merge, content conflicts, add/add and delete/modify, and
  path additions/removals and mode changes (these fail closed and leave the
  branch and worktree unchanged). It does not carry over the original commit
  message; the default is `Cherry pick <oid>` with `-m` as an override. No
  `CHERRY-PICK --abort`/`--continue` lifecycle exists yet.
- M303 is bounded to 2,048 records and 65,536 LCS cells per side; larger inputs
  fall back to whole-file markers. M305 accepts one-sided path additions/removals
  and `100644`↔`100755` changes; add/add and delete/modify conflicts remain
  fail-closed. M304/M305 CMS proof used synthetic verified fetch stubs; M306
  separately qualifies live transport with a tiny controlled branch.
- `MAINT 0600` was restored to the CP directory on 2026-11-26 after the
  web-console candidate `CANDGD` was found to have dropped both `MDISK 600`
  (GIT600) and `MDISK 0601`. Only GIT600 was restored, through validated
  candidate `CANDGF80 DIRECT A`; rollback source `CANDGD DIRECT C` and backup
  `CANDGD DRBK26 C` remain on `02CC`.

- Live network `GIT PULL` and `GIT CLONE` pass through the workstation TLS
  bridge on `0601 B`. Native guest TLS remains unsupported. The client still
  requires an explicit repository filemode in non-COMMAND/batch contexts; when
  invoked as COMMAND without a filemode, CLONE prompts on terminal. The final
  clean one-shot clone completed in 45.83s with 224
  objects and 209 files.
- M304 GitHub Actions run `45922512194` passed, including the Linux-only
  `MAP`/`CONFIG`/`BACKUP` checks that cannot run on this Mac.
- Old runtime EXEC backups remain on G as `* M300BK G`; VMARC archive of all
  20 pre-update EXECs is `M300BK VMARC G`. VMARC itself is installed on A;
  original binary retained as `VMARCRAW MODULE A`.
- Test fixture state was restored from `M300TEST VMARC G`; four test commits
  and their trees/blobs remain unreachable in G (no objects were erased).

## Read next

1. [`ROADMAP.md`](ROADMAP.md) — missing features and tracked issues.
2. [`docs/INDEX.md`](docs/INDEX.md) — what every doc is (current / history / runbook).
3. [`CHANGELOG.md`](CHANGELOG.md) — delivered milestones, newest first.
4. [`NOTES.md`](NOTES.md) — detailed chronological work log.
5. [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`AGENTS.md`](AGENTS.md) — how to validate and contribute.

`docs/CURRENT_STATE.md` is **history**, not current state.
