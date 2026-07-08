# PawPal+ (Module 2 Project)

You are building **PawPal+**, a Streamlit app that helps a pet owner plan care tasks for their pet.

## Scenario

A busy pet owner needs help staying consistent with pet care. They want an assistant that can:

- Track pet care tasks (walks, feeding, meds, enrichment, grooming, etc.)
- Consider constraints (time available, priority, owner preferences)
- Produce a daily plan and explain why it chose that plan

Your job is to design the system first (UML), then implement the logic in Python, then connect it to the Streamlit UI.

## What you will build

Your final app should:

- Let a user enter basic owner + pet info
- Let a user add/edit tasks (duration + priority at minimum)
- Generate a daily schedule/plan based on constraints and priorities
- Display the plan clearly (and ideally explain the reasoning)
- Include tests for the most important scheduling behaviors

## ✨ Features

Each feature below is a small, independently tested method on `Scheduler` (or
`Task`) in `pawpal_system.py`:

- **Priority sorting** — `sort_tasks` orders tasks highest-priority first, with
  shortest duration breaking ties; optional `group_by_category` keeps related
  tasks adjacent. Fixed-time appointments always lead, in chronological order.
- **Sorting by time** — `sort_by_time` lists tasks purely by `fixed_time`,
  sending untimed ("any time") tasks to the end — a clean day-at-a-glance view.
- **Filtering** — `filter_tasks` narrows by pet and/or completion status;
  `collect_tasks` flattens tasks across an owner's pets, dropping completed ones.
- **Time-budget planning** — `build_plan` greedily places tasks that fit the
  remaining minute budget and records the rest in a `skipped` list.
- **Blackout windows & back-to-back placement** — `resolve_conflicts` /
  `_next_free_start` sequence tasks with no overlap and push them past any
  `HH:MM-HH:MM` blackout window.
- **Conflict warnings** — `detect_time_conflicts` flags two tasks booked at the
  exact same clock time (naming the pets), and `detect_conflicts` reports
  appointments the planner had to move to make the day fit.
- **Daily / weekly recurrence** — `Task.next_occurrence` builds the next instance
  (due date advanced by `timedelta`), and `mark_task_complete` marks a task done
  **and auto-queues that next occurrence onto the pet**.
- **Intra-day recurrence** — `expand_recurring` fans a task with `interval_hours`
  (e.g. meds every 8h) into spaced, time-anchored occurrences.
- **Explainable output** — `DailyPlan.explain` narrates why each task was placed
  or skipped; `to_table` renders the plan for the Streamlit UI.

## Getting started

### Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Suggested workflow

1. Read the scenario carefully and identify requirements and edge cases.
2. Draft a UML diagram (classes, attributes, methods, relationships).
3. Convert UML into Python class stubs (no logic yet).
4. Implement scheduling logic in small increments.
5. Add tests to verify key behaviors.
6. Connect your logic to the Streamlit UI in `app.py`.
7. Refine UML so it matches what you actually built.

## 🖥️ Sample Output

Given a 120-minute budget starting at 08:00 with a 12:00–13:00 blackout, and the
tasks *Morning walk*, *Breakfast*, *Heartworm meds*, *Puzzle feeder*, and *Brush coat*,
`plan.explain()` produces:

```
Daily plan for 2026-07-07:
  08:00 — Heartworm meds (5 min) [priority: high] — High priority (5 min) — fits the remaining 120 min budget.
  08:05 — Breakfast (10 min) [priority: high] — High priority (10 min) — fits the remaining 115 min budget.
  08:15 — Morning walk (30 min) [priority: high] — High priority (30 min) — fits the remaining 105 min budget.
  08:45 — Puzzle feeder (20 min) [priority: medium] — Medium priority (20 min) — fits the remaining 75 min budget.
Total scheduled time: 65 min.
Skipped (no time left): Brush coat.
```

High-priority tasks are placed first (shortest-first on ties), the low-priority
*Brush coat* is skipped once it no longer helps, and every remaining task clears
the budget.

## 🧪 Testing PawPal+

```bash
# Run the full test suite:
python -m pytest

# Run with coverage:
python -m pytest --cov
```

**What the tests cover.** 40 tests exercise every scheduling behavior end to end:

- **Sorting correctness** — priority-then-duration ordering, `group_by_category`
  keeping categories adjacent, fixed-time appointments leading in chronological
  order, `sort_by_time` sending untimed tasks last, and a stable tiebreak for
  tasks booked at the same clock time.
- **Recurrence logic** — completing a daily task appends tomorrow's occurrence to
  the pet, weekly advances by a week, one-off tasks add nothing, intra-day
  `interval_hours` fans out into spaced occurrences (capped at 24), and
  `next_occurrence` advances from *today* rather than a prior due date.
- **Conflict detection** — `detect_time_conflicts` flags exact same-time bookings
  (and stays quiet otherwise), while `build_plan` catches overlapping-but-unequal
  times that the string check deliberately misses.
- **Time budget & filtering** — tasks are placed back-to-back, pushed past
  blackout windows, skipped when the budget runs out (with the exact-fit boundary
  pinned), and filtered by pet/completion status.

Successful run:

```
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.1.1, pluggy-1.6.0
rootdir: \\wsl.localhost\Ubuntu\home\Projects\Collin_ai110-module2show-pawpal-starter-main
collected 40 items

test_pawpal.py ......................................                    [ 95%]
tests\test_pawpal.py ..                                                  [100%]

============================= 40 passed in 0.13s ==============================
```

**Confidence level: ★★★★☆ (4/5).** All 40 tests pass and cover the core logic
plus its sharp edges. Held back from 5 because the suite has documented one real
limitation — `detect_time_conflicts` only matches identical `fixed_time` strings,
so overlapping-but-unequal appointment times slip past that specific check (the
greedy `build_plan` still catches them).

## 📐 Smarter Scheduling

Beyond the greedy day-planner, PawPal+ implements several standalone scheduling
algorithms. Each is a small, independently tested method in `pawpal_system.py`;
`main.py` is a terminal demo that exercises all of them end-to-end
(`python main.py`).

### Sorting behavior

- **By priority** — `Scheduler.sort_tasks` orders tasks highest-priority first,
  shortest duration breaking ties. With `group_by_category`, categories are
  ranked by their best member and kept adjacent. Time-anchored tasks lead
  chronologically (delegating flexible tasks to `Scheduler._sort_flexible`).
- **By time** — `Scheduler.sort_by_time` orders tasks purely by their
  `Task.fixed_time` (`"HH:MM"`) attribute, sending untimed ("any time") tasks to
  the end. Handy for listing the day's appointments in chronological order.

### Filtering behavior

- **By pet and/or completion status** — `Scheduler.filter_tasks(tasks, completed=None, pet_name=None)`
  returns only the tasks matching the given criteria; either argument is
  optional, and `None` means "don't filter on this".
- **Across an owner's pets** — the module helper `collect_tasks(owner, pet_names=None, include_completed=False)`
  flattens tasks from selected pets, dropping completed ones by default.
- **By time budget** — `Scheduler.fits` / `Scheduler.build_plan` place a task
  only if it fits the remaining budget, else record it in `DailyPlan.skipped`.

### Conflict detection

- **Same-time bookings** — `Scheduler.detect_time_conflicts(tasks)` is a
  lightweight check that groups tasks by exact `fixed_time` and returns a list of
  warning strings (naming the pets involved) instead of raising, so the caller
  can print them and keep running.
- **Placed-plan overlaps** — `Scheduler.detect_conflicts` flags overlapping slots
  and appointments that couldn't land at their requested time; `Scheduler._next_free_start`
  and `Scheduler.resolve_conflicts` place tasks back-to-back and push them past
  any `HH:MM-HH:MM` blackout window.

### Recurring task logic

- **Across days** — a `Task` with `Task.frequency` set to `DAILY` or `WEEKLY`
  repeats: `Task.next_occurrence(today)` builds the next instance with a
  `due_date` advanced by `timedelta` (one day / one week), and
  `Scheduler.mark_task_complete(pet, task, today)` marks the task done **and
  auto-appends that next occurrence to the pet**.
- **Within a day** — a `Task` with `recurring=True` and `Task.interval_hours`
  (e.g. meds every 8h) is fanned out into spaced, time-anchored occurrences by
  `Scheduler.expand_recurring`.

## 📸 Demo Walkthrough

### The Streamlit app (`streamlit run app.py`)

**What you can do**

- **Enter owner & pet info** — owner name, pet name, and species (dog / cat / other); add multiple pets in one session.
- **Set constraints** — time available (min), preferred start time (HH:MM), "group by category", and blackout windows (e.g. `12:00-13:00`).
- **Add & track tasks** — title, duration, priority, category, which pet, an optional fixed time, and an optional "recurs every N hours". Each task gets a **Done** toggle so completion filtering is meaningful.
- **Filter before scheduling** — choose which pets to schedule for and whether to include completed tasks.
- **Generate the schedule** and read the reasoning.

**Example workflow**

1. Add a pet → **Add pet** (e.g. *Mochi*, dog).
2. Set constraints → 120 min available, start `08:00`, blackout `12:00-13:00`.
3. Add tasks → *Morning meds* (5 min, high, `08:00`), *Litter clean* (10 min, `12:00`, for Rex), *Vet visit* (30 min, `12:00`).
4. Click **Generate schedule** → PawPal+ shows the plan.

**Key Scheduler behaviors surfaced in the UI**

- A **⏰ Appointments (chronological)** table built from `sort_by_time`.
- A **⚠️ Double-booked** `st.warning` at the top when two tasks share a clock time (from `detect_time_conflicts`) — it names the pets and suggests moving one.
- The **🗓️ Today's plan** `st.table` (priority-sorted, budget-fit, placed around blackouts), a **Skipped** notice when time runs out, and a separate note for tasks the planner had to move.
- An expandable **Why this plan?** panel with the full `explain()` narrative.

> **How conflicts are presented, and why.** A pet owner can't act on a stack
> trace — they can act on *"you've booked two things at 12:00."* So same-time
> double-bookings surface as a plain-language `st.warning` **before** the plan,
> naming the pets and the time and suggesting a fix ("move one"). It's
> non-blocking (the plan still generates) and kept visually distinct from the
> planner's own adjustments, so the owner immediately knows which warnings need
> *their* decision versus which are just informational.

### The terminal demo (`python main.py`)

`main.py` exercises the sorting, filtering, recurrence, and conflict-detection
methods end to end. Sample output:

```
=== Tasks as entered (out of order) ===
     18:00  Evening walk     Mochi  [open]
     08:00  Morning meds     Mochi  [open]
     12:30  Lunch feeding    Mochi  [open]
     12:00  Litter clean     Rex    [open]

=== Sorted by time (Scheduler.sort_by_time) ===
     08:00  Morning meds     Mochi  [open]
     12:00  Litter clean     Rex    [open]
     12:30  Lunch feeding    Mochi  [open]
     18:00  Evening walk     Mochi  [open]

=== Filter: only Mochi's tasks (Scheduler.filter_tasks) ===
     18:00  Evening walk     Mochi  [open]
     08:00  Morning meds     Mochi  [open]
     12:30  Lunch feeding    Mochi  [open]

=== Filter: only open (not completed) tasks ===
     18:00  Evening walk     Mochi  [open]
     08:00  Morning meds     Mochi  [open]
     12:30  Lunch feeding    Mochi  [open]
     12:00  Litter clean     Rex    [open]

=== Complete a DAILY task -> next occurrence auto-created ===
  Completing 'Morning meds' on 2026-07-07...
  New occurrence: 'Morning meds' due 2026-07-08 (completed=False)

=== Conflict detection (two tasks at the same time) ===
  Warning: 2 tasks share 12:00 - Vet visit (Mochi), Litter clean (Rex).
```

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or link to a demo video here -->
