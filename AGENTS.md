# HabitTracker

- **Domain vocabulary & grading invariants**: read [`docs/GLOSSARY.md`](docs/GLOSSARY.md) and [`docs/adr/`](docs/adr/) before changing domain, task, MVD, or streak behavior.
- **Review rules**: read [`CODING_STANDARDS.md`](CODING_STANDARDS.md) during code review.
- **Backend tests**: run `../../.venv/bin/pytest` from `habit_tracker/backend` (Python venv is at repo root `.venv`).
- **Frontend toolchain**: `node`/`npm`/`npx` live under `/snap/bin` (run frontend test and typecheck commands outside the default sandbox when `/snap/bin` is unmounted).
- **Code search**: pass `--exclude-dir=node_modules --exclude-dir=dist --exclude-dir=__pycache__ --exclude-dir=.pytest_cache` to `grep` when `rg` is unavailable.
