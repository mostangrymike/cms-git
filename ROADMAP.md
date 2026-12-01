# Roadmap

**Canonical gap/TODO list for `cms-git`.** Each behavioural item must land with
a host guard under `tests/` and must not claim CMS target proof from host/CI
success alone. Tracked as GitHub issues where noted.

Status legend: **Missing** (no implementation), **Narrow** (implemented with
documented restrictions), **Hygiene** (docs/repo cleanup).

## 1. Merge and conflict handling — [#214](https://github.com/mostangrymike/cms-git/issues/214)

| Item | Status | Notes |
|---|---|---|
| First-class `GIT MERGE` verb | Narrow | M301 adds local branch merge; M304 adds fetched-tip `PULL` conflict/auto-merge orchestration; M305 adds structural changes. M306 qualifies live bridge pull on 2026-11-27. |
| Record-level three-way merge | Narrow | M303 auto-merges non-overlapping and adjacent record edits with bounded LCS hunks; oversized inputs fall back to whole-file markers. |
| Conflict markers / conflicted state | Narrow | M302/M304 persist `GITMERG MERGE G` for local and fetched-tip merges, report `UU`, and localize markers to overlapping record hunks. |
| `merge --abort` / `--continue` | Narrow | M302 restores the pre-merge local branch on abort and creates a two-parent commit on continue; CMS-validated. |
| Merge path additions/removals | Narrow | M305 stages one-sided additions/removals through the persistent merge lifecycle; add/add and delete/modify conflicts remain fail-closed. |
| Merge mode changes | Narrow | M305 stages `100644`↔`100755` changes in a `GITMODE` sidecar and preserves them in two-parent merge trees. |
| Local merge without a remote fetch | Narrow | M301–M303 add `GIT MERGE <branch>` for local fast-forward, whole-blob, and bounded record-level merges; M304 adds fetched-tip orchestration. Host- and CMS-validated. |

## 2. History editing and worktree — [#213](https://github.com/mostangrymike/cms-git/issues/213)

| Item | Status | Notes |
|---|---|---|
| `cherry-pick` | Narrow | M307 replays a verified single-parent commit onto the current branch through the M301–M305 three-way merge stack and applies it with `MERGE-HEAD`. Root/merge commits, conflicts, add/add, delete/modify, and structural adds/deletes/mode changes fail closed; message defaults to `Cherry pick <oid>` with `-m` override. Host-proven only. |
| `rebase` | Target-qualified | M319 adds non-interactive first-parent replay for 1–16 commits, durable `GITREB` abort state, fast-forward handling, and reset-based rollback. On G, no-op and no-state `--abort` were qualified; on 2026-11-30 CMS B a disposable 2-commit modify-only replay completed in 6.24s with clean status/log/refs/workfiles. No `--continue`, merge commits, conflicts/structural replay, or original-author preservation. |
| `revert` | Target-qualified | M319 reverses one verified single-parent commit through the existing three-way replay stack. On G, structural change failed closed; on 2026-11-30 CMS B a successful modify-only revert completed in 2.32s with clean status, correct log, and restored file content. Conflicts, merge commits, and structural changes remain fail-closed. |
| `stash` / `stash pop` | Narrow | M308 saves a single snapshot of tracked workfiles in a `GITSTASH` sidecar and pops it through the verified cherry-pick replay. No untracked files, staged additions, deletions, structural changes, or multiple slots; at most 16 mapped paths. CMS-tested. |
| `reset --hard` | Target-qualified | M319 moves the current branch with verified commit targets and rewrites mapped workfiles through the pull transaction with rollback. On G, reset to `HEAD~1` and back each completed in about 7.1s after new workfiles inherited the mapped filemode. Untracked files and partial-worktree behavior remain narrow. |
| `restore` | Narrow | Staged-content alias (M246). |
| `diff` with content | Narrow | M309 emits bounded LCS-aligned `-`/`+` records, with old/new OIDs, for index or worktree diffs; name-only remains opt-in. No unified hunk headers, context lines, binary diffs, or final-newline-only reporting; ceilings are 2,048 records and 65,536 LCS cells per side. CMS-tested. |
| Full-tree checkout | Narrow | M312–M316 support 4,096 mapped files, exact framed wide/raw workfiles, runtime-name isolation, direct native import, and native first checkout. Final clean one-shot clone completes in 45.83s; [#256](https://github.com/mostangrymike/cms-git/issues/256) is closed. |
| `blame` | Target-qualified | M319 emits OID provenance for ordinary text lines over a bounded first-parent history. On B, line provenance and a shallow boundary were produced. M329 fixes packed-full readloose arg parsing and packed blob/tree reads, so packed-only ancestors work for BLAME/DIFF. Binary/wide content, merge commits, and histories over 64 commits fail closed. |
| `.gitignore` semantics | Narrow | GITIGNOR REPO on repo filemode supports comments, literal names, * ? globs, ! negation, and trailing `/` (CMS approx: `NAME/` => `NAME.*`) for untracked STATUS scan. No `.gitignore` file mapping or full Git path-segment semantics. |
| Untracked files in default `status` | Narrow | Opt-in only (M298). |
| Hooks | Narrow | CMS-native `PRECOMMT EXEC <fm>` (before commit, non-zero aborts) and `POSTCOMT EXEC <fm>` (after ref update/CAS PASS, failure reported) on `COMMIT-STAGED`, `COMMIT-STAGED-REF`, merge, merge --continue, cherry-pick, revert, and pull-merge/automerge paths. Rebase/stash-pop flow through cherry-pick; stash save flows through COMMIT-STAGED. Hook args pass `objectfm event [oid]`; `--no-verify` skips commit hooks; env and `.git/hooks` compatibility are not implemented. |

## 3. Content and trees

| Item | Status | Notes |
|---|---|---|
| Binary workfiles | Narrow | M313 preserves exact bytes in framed records; wide/raw files display frame bytes rather than ordinary CMS text. |
| Nested paths outside hex PATH map | Narrow | 6g hex `PATH` map only. |

| Submodules / Gitlinks | Missing | Counted, never dereferenced. |
| Unsupported tree modes | Missing | Fail closed. |

## 4. Transport and remotes — [#216](https://github.com/mostangrymike/cms-git/issues/216)

| Item | Status | Notes |
|---|---|---|
| Repository minidisk selection | Narrow | M306 keeps runtime/support files on G and uses `--FM <letter>` for per-minidisk repository data; clone validates capacity and an empty namespace. |
| Credential-at-rest protection | Narrow | `GHCRED` remains plaintext. M321 documents CP minidisk controls, backup exclusion, bridge-side injection, token rotation, and the absence of secure wipe/native TLS in `SECURITY.md`. |
| Deep clone / `--unshallow` | Partial | M325 adds a compact OID-to-PACK index and cold `PACK-READ`; M326 makes LOG read packed ancestors. M327 adds `DEPTH n`/`--unshallow` to `GIT FETCH-PACK`/`GIT PULL`, sidecar refresh with numbered backups, and the protocol's second `done`. CMS B verified depth 1 (3 objects) to depth 2 (7 objects) on `octocat/Hello-World`. A host bridge drain fix removed the 1.09 MB receive abort; importer still expands objects loose, so full history on large repos remains disk/time limited. |
| Multi-remote fetch / `fetch --all` / prune | Narrow | M321 fetches the current branch from one or all configured remotes with unique retained artifacts and CAS tracking refs. Prune removes stale tracking refs only after successful discovery. No all-branch refspec fetch. CMS B (2026-12-01, bridge, octocat/Hello-World depth 1): `FETCH m321t`, `FETCH --prune m321t`, `FETCH --all` (single remote) RC 0, 35-70s. Multi-remote mixed-success, private remotes, and push-side M321 items remain host-proven only. |
| Push force-with-lease | Narrow | M321 compares tracking-ref or explicit expected-old OIDs with a fresh advertisement before non-fast-forward updates. Exact ref acceptance and tracking-ref CAS are required. Host-proven only. |
| Push branch/tag deletion | Narrow | M321 requires `delete-refs`, uses the advertised old OID and zero target, preserves local refs, and CAS-deletes branch tracking refs. Host-proven only. |
| Commit signing / author identity | Missing | Deterministic default metadata. |

## 5. Object store and integrity — [#215](https://github.com/mostangrymike/cms-git/issues/215)

| Item | Status | Notes |
|---|---|---|
| `fsck`-equivalent sweep | Narrow | M320 re-hashes every loose object and raw PACK, then verifies every REF2 target and preserves a unique inventory artifact. M324 persists shallow roots; M326 validates `GITSHAL REPO` and each compact `OIDX` count inside FSCK. M329 validates IDX record format/count/offsets. Native `GITFIN IDXCHECK` verifies every compact index entry resolves from the PACK (CMS A: S4PACK 8/8 PASS). Native `GITFIN REACH` walks refs/shallow roots through loose and OIDX-backed packed objects, reporting reachable, dangling-loose, and dangling-packed counts; GIT.EXEC FSCK uses it with 50s/60s time budgets (CMS G: RC 0, 116.31s, 384 reachable, 1241 dangling loose, 7 dangling packed, 17 refs, 26 packs). FSCK auto-generates missing compact OIDX when budget allows (CMS G: S4PACK regenerated). Packed traversal without OIDX at REACH time still limited if index missing and budget exceeded. |
| Alternates / shared store | Missing | — |
| Incremental repack | Implemented | Default `GIT REPACK` is incremental: it packs only reachable objects that still have a loose copy into a new pack and leaves existing packs untouched. `-a` packs the full reachable closure; `-d` removes redundant loose copies, and with `-a` also removes superseded packs. CMS B verified 8 reachable objects with only 3 loose packed incrementally into `PACK0002` while `PACK0001` stayed registered; `-a LIMIT=1` enumerated all 8; a second incremental run reported no loose reachable objects. |
| Depth-1 history boundary | Narrow | M311 sends `deepen 1`; M324 persists upload-pack `shallow` roots in `GITSHAL REPO` through `GIT SHALLOW-SET`/`SHALLOW-LIST` and `GITPOST`. LOG reports the recorded root and fails closed for an unrecorded missing parent. CMS B verified boundary `BE43A71F...` and fail-closed `LOG MISSING PARENT NOT MARKED SHALLOW`. Full history and `--unshallow` remain missing. |

## 6. CI and tests — [#217](https://github.com/mostangrymike/cms-git/issues/217)

- The full local 161-command gate and GitHub Actions run `46187343727` pass.
  Keep the full Python host-test set and C selectors green.
- `native-stage.yml` now runs five independent host/native jobs behind the
  existing `staging` aggregate check. All prior commands remain present.
- `tests/test-status-differential.py` compares extracted production STATUS logic
  with reference Git porcelain v1 for staged, unstaged, deleted, added, clean,
  and pathspec-filtered states.
- No automated CMS target run; native proof is manual.

## 7. LOG formatting — [#218](https://github.com/mostangrymike/cms-git/issues/218)

| Item | Status | Notes |
|---|---|---|
| `LOG --oneline` | Target-qualified | M317 emits an 8-character OID plus verified subject over the bounded loose first-parent walk. CMS G run: 26.76s for three commits. |
| `LOG --graph` | Target-qualified | M317 renders deterministic commit lanes from verified all-parent topology. CMS G run: 28.32s for four commits. Native sealed-generation fallback and full Git lane art remain unsupported. |

## 8. Revision DIFF — [#219](https://github.com/mostangrymike/cms-git/issues/219)

| Item | Status | Notes |
|---|---|---|
| Revision-to-revision DIFF | Target-qualified | M318 compares authenticated loose trees without reading the worktree, including `HEAD~1`, name-only, content, and mode-only changes. CMS G runs: 6.27–6.64s. |
| `DIFF --stat` | Target-qualified | M318 reports bounded LCS insertions/deletions, binary/oversize markers, a `+/-` bar, and a summary. CMS G run: 6.64s. |

## Suggested order

1. Target-qualify M317–M322 on CMS without changing protected repository data.
2. Persist shallow roots and implement the split raw-PACK store from `docs/M320-OBJECT-STORE.md`.
3. Add a vetted credential service or encryption library; do not deploy ad-hoc encoding.
4. Expand differential coverage beyond STATUS after the CI split is measured.

- Note: Full-history measurement blocked; M273P021 PACK A on A is corrupted (PIPE premature EOF, no backup).
