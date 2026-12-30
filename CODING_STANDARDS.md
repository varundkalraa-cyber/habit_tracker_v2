# Coding Standards

Rules checked during code review alongside `docs/GLOSSARY.md` and `docs/adr/`.

## State-Transition Invariants Across All Entrypoints

Every domain invariant on `Domain`, `Task`, `DailyLog`, or `DomainResult` must hold across **all** write entrypoints (`POST`, `PUT`, `PATCH`, `DELETE`), not just the primary action route. Date-sensitive routes must inject `Depends(get_request_today)` rather than calling bare `get_today()`. Verify new or changed invariants at the HTTP route seam (`habit_tracker/backend/tests/test_*_routes.py`) in addition to service tests.

## Glossary Alignment

When a change alters the lifecycle, constraints, or error codes of a core domain concept, update `docs/GLOSSARY.md` (and any affected ADR under `docs/adr/`) in the same change so domain terms stay a single source of truth.

## Error Mapping

Follow ADR-0003: state conflicts (`DOMAIN_ARCHIVED`, `TASK_INACTIVE`, `ONE_OFF_TASK_CANNOT_BE_DEACTIVATED`, duplicate active names, primary-domain cap) raise `ConflictError` (HTTP 409) with a stable `UPPER_SNAKE_CASE` `code`; input/domain validation breaches raise `DomainValidationError` (HTTP 422).
