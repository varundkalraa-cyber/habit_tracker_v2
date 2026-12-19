# Unified Domain Model (`Domain.is_primary`)

We are removing the separate `Secondary` (`secondary_domains`) and `SecondaryTask` (`secondary_task`) tables and modeling all habit categories in `Domain` (`domains`) + `Task` (`tasks`), distinguished solely by `Domain.is_primary`. All domains share identical `minimum`, `DailyLog`, MVD, and streak rules in v1, with `is_primary` acting strictly as a priority/grouping flag.

## Considered Options

- **Keep parallel `Secondary` / `SecondaryTask` tables**: Rejected because `Domain` already carried an `is_primary` flag, creating contradictory modeling and forcing duplicate logging/grading tables if secondary domains were ever tracked.
- **Unified `Domain` + `Task` with `is_primary` (chosen)**: Eliminates table duplication, keeps one tracking loop for all domains, and preserves the ability to separate primary vs. secondary domains in the UI.

## Consequences

- `Domain` gains a required `minimum` (`>= 1`) column so every domain is self-contained for `compute_domain()`.
- `models/secondary.py`, `models/secondary_tasks.py`, and their corresponding tests will be removed, and `User.secondary_domains` will be dropped.
