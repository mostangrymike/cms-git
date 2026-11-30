# M320 object-store integrity and deep-history design

## Current decision

Depth-1 clone remains the default. The client does not expand full history into
loose objects on the repository minidisk.

M320 adds `GIT FSCK`, a read-only integrity sweep over three surfaces:

- Every loose `GITOBJ` file is re-hashed by native `GITFIN SWEEP`.
- Every raw `PACK` file is checksummed, inflated, delta-reconstructed, and
  re-hashed by native `GITFIN PACKCHECK`.
- Every `REF2` target is resolved through `GIT VERIFY-OBJECT`.

The command preserves all objects and PACK files. It writes a uniquely named
`FSCKnnn LIST` inventory and leaves that inventory in place. It never prunes,
repacks, erases, releases extents, or changes the selected minidisk.

This first sweep does not yet prove complete graph reachability, classify
dangling objects, or validate custom `STAGE`/`INDEX` pairs. Since M324, upload-pack `shallow` lines are persisted in `GITSHAL REPO` and
the LOG walk reports `LOG SHALLOW BOUNDARY` only for recorded roots. A missing
parent with a shallow file present now fails closed. The cold-store reader,
graph reachability, dangling classification, and `STAGE`/`INDEX` audit remain
unimplemented. Those limits stay explicit in `ROADMAP.md`.

## Measured block usage

The repository minidisk has 288,000 gross 4 KiB blocks. Clone admission
currently requires 180,000 free blocks.

The 2026-11-28 host measurement used all objects reachable from `--all` in this
repository. Object sizes came from `git cat-file --batch-check`; the compressed
size came from `git pack-objects --all --stdout`.

| Representation | Objects | Bytes | 4 KiB blocks | Fits 180,000-block admission |
|---|---:|---:|---:|---|
| Raw PACK | 14,204 | 5,859,741 | 1,431 | Yes |
| Current loose encoding, per-file rounding | 14,204 | 1,142,744,828 | 288,404 | No |
| Current `STAGE` model, LRECL 4096 | 14,204 | 521,709,463 body bytes | 284,869 records | No |

The loose model uses the current 32-byte `DATA` records and rounds each object
file separately. The stage model counts one header record plus one 2,000-byte
body record per object. It is a block-count model, not a CMS `LISTFILE (ALLOC)`
measurement.

Historical target evidence points to the same conclusion:

| Case | Measured result |
|---|---|
| Full request before M311 | 11,960 objects; 3,988,066-byte PACK |
| Correct depth-1 request | 224 objects; 1,086,006-byte PACK |
| Historical LRECL-64 stage | 3,864,799 records; 62,189 CMS blocks |
| Final clean depth-1 clone | 224 objects; 209 files; 45.83 seconds |

The compressed full PACK is small enough. Loose expansion and the current
custom stage representation are the capacity blockers.

## Split-store design

Use two minidisks with one repository remaining on its selected minidisk:

1. Keep refs, worktree state, recent loose objects, and the depth-1 fast path on
   the repository minidisk.
2. Store older history as raw hexadecimal PACK files on a second accessed
   minidisk.
3. M327 deepening keeps the raw pack and rewrites only the shallow boundary;
   it does not yet switch the importer to raw-only retention.
3. M325 added a compact OID-to-PACK index (`GIT PACK-INDEX`, `<pack> OIDX`) and
   a raw-PACK `PACK-READ` path through `GITFIN INDEX`/`CAT`. M326 made LOG read
   packed commits, trees, and blobs, and made FSCK validate the index count and
   `GITSHAL REPO`. Do not use the current large custom `STAGE` representation
   as the cold-store format.
4. Extend `GITPACKS REPO` records with PACK identity, checksum, object count,
   and filemode.
5. Add ordered multi-minidisk lookup with an explicit duplicate-copy policy.
6. Teach LOG, DIFF, BLAME, and ancestry walks to read packed ancestors instead
   of failing closed at a loose-only boundary.
7. Persist shallow roots (`GITSHAL REPO`, done in M324) so FSCK can separate
   expected truncation from corruption; the FSCK consumer is still pending.

A raw PACK plus compact index is the preferred first implementation. It uses
roughly 1,431 blocks for the current full compressed history before index
overhead. A split loose store would require roughly 288,404 blocks and remains
too large for one 288,000-block minidisk.

## Required target measurements

Before implementing the cold-store reader, measure these on CMS with
`LISTFILE ... (ALLOC)`:

- Current full PACK, current LRECL-4096 `STAGE`, `INDEX`, and loose encodings.
- Compact-index size for the full OID set.
- Sequential PACK scan time and random object-read time.
- Peak memory under the existing 16 MiB object and 64 MiB resident caps.
- End-to-end deep LOG and DIFF commands against the 120-second limit.

Host models and CI do not replace those target measurements.
