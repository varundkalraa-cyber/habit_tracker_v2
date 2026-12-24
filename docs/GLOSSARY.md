# HabitTracker

Personal daily habit-discipline tracking centered on explicit per-domain grading, streak protection, and bounded Minimum Viable Day recovery.

## Language

### Core Concepts

**User**:
An authenticated person who owns **Domains**, **Tasks**, **Days**, **Daily Logs**, and **Domain Results**.
_Avoid_: Account, member, profile

**Domain**:
A daily habit area (such as Coding or Fitness) that defines a daily **Minimum**, groups **Tasks**, and produces at most one **Domain Result** per calendar date.
_Avoid_: Habit, category, bucket

**Primary Domain**:
A high-priority **Domain** (capped at most 3 active **Primary Domains** per **User**) surfaced first in daily tracking views while following the exact same grading, **MVD**, and **Streak** rules as any other **Domain**.

**Secondary Domain**:
A lower-priority **Domain** grouped below **Primary Domains** in daily tracking views while sharing identical grading, **MVD**, and **Streak** rules.
_Avoid_: Sub-domain

**Archived Domain**:
A soft-deactivated **Domain** excluded from active daily checklists and read-only for new **Daily Logs** or grading, while remaining visible in historical **Day** and **Domain Result** views and freeing its name for reuse by a new active **Domain**.
_Avoid_: Deleted domain, disabled habit

**Minimum**:
The positive integer number of completed active **Tasks** required to earn a **WIN** for a **Domain** in normal grading mode.
_Avoid_: Target, quota, goal

**Task**:
An actionable checklist item belonging to a **Domain**, scheduled either as a **Recurring Task** or a **One-off Task**, while preserving its historical **Daily Logs** across past dates.
_Avoid_: Habit item, action, todo

**Recurring Task**:
A **Task** (`is_recurring = true`) that repeats on every calendar date on or after its `active_from` date until soft-deactivated (`is_active = false`), excluding it from future grading while preserving historical **Daily Logs**.

**One-off Task**:
A single-day **Task** (`is_recurring = false`) that applies only on its `active_from` date, cannot be soft-deactivated (`ONE_OFF_TASK_CANNOT_BE_DEACTIVATED`), and automatically clears from future **Day** checklists and default active **Domain** task lists after `active_from` passes (remaining visible in **History** on logged dates and under `include_archived=true`).

**MVD Task**:
An active **Task** designated as part of the minimum floor required to earn an **MVD** outcome when **MVD** mode is activated for its **Domain**.

**Daily Log**:
A single calendar date's completion record and optional task note for one **Task**, saved incrementally as an in-progress draft without automatically grading the parent **Domain**.
_Avoid_: Check-in, entry

**Day**:
The date-level record for a **User** on a specific calendar date, holding overall day notes independently of per-domain outcomes.

**Domain Result**:
The explicit daily graded **Status** (`WIN`, `LOSS`, or `MVD`) recorded for one **Domain** on a specific calendar date, paired with an **MVD Reason** whenever the **Status** is `MVD`.
_Avoid_: Day score, grade, summary

### Daily Outcomes & Rules

**Status**:
The graded outcome of a **Domain Result**, restricted to **WIN**, **LOSS**, or **MVD**.

**WIN**:
A **Domain Result** earned in normal mode when completed active **Tasks** meet or exceed the **Domain**'s **Minimum**; the only **Status** that increments a **Streak**.

**LOSS**:
A failed **Domain Result** caused by completing fewer active **Tasks** than the **Minimum** in normal mode, missing at least one active **MVD Task** in **MVD** mode, or leaving an **Unlogged Day** before the **Evaluation Cutoff**.
_Avoid_: Fail, skip

**MVD**:
Minimum Viable Day — a domain-specific reduced-effort recovery mode requiring a non-empty **MVD Reason** and completion of every active **MVD Task** for that **Domain**, pausing the **Streak** instead of incrementing it.
_Avoid_: Cheat day, rest day, skip day

**MVD Reason**:
The mandatory explanation recorded on a **Domain Result** whenever a **Domain** is graded as **MVD** on a date.
_Avoid_: Excuse, comment

**Unlogged Day**:
Any calendar date missing a **Domain Result** between a **Domain**'s first recorded date and its **Evaluation Cutoff**, treated as a **LOSS** during **Streak** and **Warning** evaluation.

**Evaluation Cutoff**:
The inclusive end date used to evaluate live **Streak** and **Warning** metrics for a **Domain**: today if that **Domain** already has a **Domain Result** for today, otherwise yesterday.

**Weekly MVD Limit**:
The hard cap of two **MVD** outcomes per Monday-through-Sunday calendar week for a single **Domain**, after which **MVD** mode is blocked for the rest of that week.

**Consecutive MVD Rule**:
The cross-week calendar-day guardrail under which two consecutive **MVD** days pause the **Streak** with a **Warning**, and a third consecutive **MVD** day resets the **Streak** to zero.

**Streak**:
The consecutive **WIN** count for a single **Domain**, incremented only by **WIN**, paused by isolated non-wins, and reset to zero only by two or more **LOSS** outcomes within a **4-Day Window** or three consecutive calendar-day **MVD** outcomes.

**4-Day Window**:
A rolling four-calendar-day lookback used to detect whether two or more **LOSS** outcomes occurred, without combining **LOSS** and **MVD** into a shared failure counter.

**Warning**:
Actionable risk signals derived from a **Domain**'s recent calendar history, including rolling **4-Day Window** loss resets, two-consecutive-day **MVD** streak-risk alerts, and trailing weekly **LOSS** and **MVD** counts.
