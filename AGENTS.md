# rbpinball agent notes

## Git / sync workflow

GitHub is the **only** channel that moves project state between machines. The repo
lives in Dropbox, so Dropbox also replicates the working tree — it does
last-writer-wins per file and has already reverted mixed states once.

- **Commit and push early and often** on `devin/1795940799-handbill-general-play`:
  at coherent checkpoints (tests green, feature landed) and at session end.
  Never leave meaningful work uncommitted.
- **Before starting work:** `git status` must be clean, then `git pull`. A dirty
  tree on arrival means the previous session left uncommitted state — resolve
  first, do not build on it.
- `data/audits (...'s conflicted copy ...)` files are Dropbox conflict junk —
  never commit them; safe to delete.

## Tests

`cd tests && /Users/adrian/mpf/bin/pytest` — the suite needs `tests/conftest.py`
(repo-root sys.path shim); suite is 299 tests.

## Tooling

- `~/tools/psd-venv` — Python 3.13 venv with `psd-tools` + Pillow (writes layered PSDs).
- `~/tools/psd-node` — Node + `ag-psd` fallback.
- Debug/scratch scripts go to `/tmp/`, not the repo.
