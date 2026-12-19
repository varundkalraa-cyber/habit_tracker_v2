# Authoritative V1 Streak, MVD, and Daily Record Policy

We are decoupling `LOSS` and `MVD` in streak evaluation, switching streak/warning/MVD logic to calendar-dated records (`{"date": date, "status": str}`) where unlogged calendar days count as `LOSS`, keeping MVD strictly **domain-specific** on `DomainResult` (storing both `status` and mandatory `mvd_reason`), and introducing a `Day` (`days`) table for date-level metadata (`notes`, `created_at`) without duplicating MVD state across models.

## Rules Decided

- **Streak increments**: Only `WIN` increments `current_streak` by 1.
- **Streak pauses**: Single `LOSS`, single `MVD`, 2 consecutive calendar-day `MVD`s (with `consecutive_mvd_warning`), and `LOSS + MVD` inside a 4-day window pause without resetting.
- **Streak resets (only 2 conditions)**:
  1. `>= 2` `LOSS` outcomes within a rolling 4-calendar-day window (`window_reset`).
  2. `3` consecutive calendar-day `MVD` outcomes, including sequences crossing week boundaries (e.g., Sun -> Mon -> Tue).
- **Weekly MVD cap (independent of consecutive rule)**: Hard cap of 2 MVDs per calendar week (Mon–Sun) per domain; a 3rd MVD in the same week is rejected so the day must be graded normally against `Domain.minimum`.
- **Unlogged days**: Any missing calendar day between recorded dates is treated as `LOSS`.
- **Domain-specific MVD & `Day` separation**:
  - One user-day can contain multiple independent domain outcomes (e.g., Coding = `WIN` while Studying = `MVD` on the same date).
  - `DomainResult` (`domain_results`, PK `(domain_id, user_id, date)`) owns both `status` (`WIN`/`LOSS`/`MVD`) and `mvd_reason` (DB check constraint enforcing non-empty `mvd_reason` whenever `status == 'MVD'`; validated at DB/service/API layer, not inside `compute_domain()`).
  - `Day` (`days`, PK `(user_id, date)`) stores date-level metadata only (`notes`, `created_at`) — no global `is_mvd` or duplicated MVD state.
  - `DailyLog` remains untouched (task-level `completed` and `feedback`).
- **Deferred to v2**: `MVD -> LOSS -> MVD` decay-pattern detection.

## Considered Options

- **Combine `LOSS` + `MVD` in a shared 4-day non-WIN counter (previous code)**: Rejected as too strict — a single `LOSS` paired with an `MVD` in 4 days should not wipe a streak, and 2 consecutive `MVD`s should warn rather than reset.
- **Store global `is_mvd` and `mvd_reason` on `Day`**: Rejected because MVD is domain-specific (Coding can `WIN` while Studying gets `MVD` on the same date); storing MVD state on `Day` would either force all domains into MVD or duplicate MVD state across `Day` and `DomainResult`.
