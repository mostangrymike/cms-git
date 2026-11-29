# Agent notes

## State precedence (authoritative)

When determining project state, gaps, or TODO, read in this order and do not
substitute older files:

1. `STATUS.md` — the only file that declares the current milestone and proof status.
2. `ROADMAP.md` — the only gap/TODO list; links GitHub issues.
3. `CHANGELOG.md` — delivered milestones.
4. `docs/INDEX.md` — classifies every doc as current/history/runbook/reference.
5. `NOTES.md`, `docs/CURRENT_STATE.md`, and `docs/*_HISTORY.md` — history only.
6. `git log --oneline` — what actually merged.

`README.md` milestone sections are historical; do not treat the first section
as current. A doc not listed in `docs/INDEX.md` is untrusted for state.

- This is a native z/VM CMS Git client: active source is `src/` (CMS REXX `*.EXEC` and C); there is no package-manager build.
- Read `CONTRIBUTING.md` and the current sections of `README.md`/`NOTES.md` before changing target behavior; these docs also retain dated milestone history.
- The main host test entrypoint is selector-based: `python3 tests/test-m203-bounded-batch.py CHECK` checks preserved test sources; use a specific selector for focused cases.
- Source-derived REXX guards use `sh tests/check-canonical-source.sh <selector>` (for example `VREF` or `M260`); the complete host gate is the command list in `.github/workflows/native-stage.yml`.
- Also run the focused standalone test when changing its area: `python3 tests/test-m273-clone-pull.py`, `test-m274-install.py`, `test-m280-pack.py`, or `test-m281-m282-push-gc.py`.
- CMS REXX records are limited to 80 columns; relevant source guards enforce this. C host checks use strict C89 where specified by the tests.
- `src/GITPFAST.EXEC` and related historical wrappers are generated on demand: `python3 scripts/restore-ph-wrappers.py CHECK` is read-only; `ALL` restores missing files only and refuses overwrites. Archived EXECs are restored with `scripts/restore-cms-exec.py`.
- Host tests/CI do not prove z/VM behavior; report CMS target validation separately and do not deploy unvalidated source as target-proven.
- Treat CMS A/G disks, existing modules, stage/index data, and scratch files as persistent user data. Do not run cleanup/apply or overwrite operations without explicit review and a verified recovery path; a static “unused” scan is not deletion authorization.
- Never print or commit CMS/GitHub credentials (including `GHCRED`, tokens, or passwords); keep local secrets outside the repository.

<!-- >>> projectmem bridge >>> -->
## projectmem (MANDATORY)

This project uses projectmem for persistent memory + workflow rules.

This project is registered with projectmem as **cms-git**.
Pass `project="cms-git"` on any projectmem tool call.

SESSION START — call these three MCP tools, in this order, BEFORE
answering ANY question about this project:

  1. `get_instructions()` — loads the project's mandatory workflow
     rules. Without this you will not know how to log work
     correctly, when to use `add_note` vs `add_decision`, or how
     the event log is structured.
  2. `get_summary()` — loads project content. Do NOT answer from
     conversation history or by re-reading package.json / README /
     source files.
  3. `get_project_map()` — loads structural layout when relevant.

BEFORE modifying ANY file:
  - Call `precheck_file(file_path)` — check failure history first.

DURING work — use MCP write tools, NEVER edit `.projectmem/`
files directly via filesystem write:
  - On a bug discovery → `log_issue(summary, location)`.
  - After each fix attempt → `record_attempt(summary, outcome)`.
  - After confirmation → `record_fix(summary)`.
  - On a design choice → `add_decision(summary)`.
  - On a gotcha / setup detail → `add_note(summary)`.
  - When a new decision REPLACES an older one → pass
    `supersedes="<old event id>"` to `add_decision`. The log stays
    append-only; the old decision is tagged retired and drops out of
    summary.md, so the summary never shows two answers to the same
    question. Get ids from `get_summary()` or `search_events(query)`.

Editing `.projectmem/summary.md` or `.projectmem/PROJECT_MAP.md`
directly bypasses event logging and breaks audit replay. The
summary file regenerates from `events.jsonl` automatically — write
via the MCP tools and the summary will follow.

Do not re-scan source files when MCP tools can give you the same
answer for a fraction of the tokens a re-scan costs. This is not optional.
<!-- <<< projectmem bridge <<< -->
