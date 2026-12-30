# HabitTracker

- **Domain vocabulary & grading invariants**: read [`docs/GLOSSARY.md`](docs/GLOSSARY.md) and [`docs/adr/`](docs/adr/) before changing domain, task, MVD, streak, or date/timezone behavior.
- **Review rules**: read [`CODING_STANDARDS.md`](CODING_STANDARDS.md) during code review.
- **Backend tests**: run `../../.venv/bin/pytest` from `habit_tracker/backend` (Python venv is at repo root `.venv`).
- **Frontend toolchain**: run `npm test` and `npm run typecheck` from `habit_tracker/frontend` (on snap-based Linux hosts where `node`/`npm` live under `/snap/bin`, run outside a sandbox that unmounts `/snap/bin`).
- **Code search**: pass `--exclude-dir=node_modules --exclude-dir=dist --exclude-dir=__pycache__ --exclude-dir=.pytest_cache` to `grep` when `rg` is unavailable.
