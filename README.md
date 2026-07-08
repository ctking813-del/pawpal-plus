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
pytest

# Run with coverage:
pytest --cov
```

Sample test output:

```
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.1.1, pluggy-1.6.0
collected 33 items

test_pawpal.py ...............................                           [ 93%]
tests\test_pawpal.py ..                                                  [100%]

============================= 33 passed in 0.13s ==============================
```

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

Run `streamlit run app.py`, then:

1. **Enter owner & pet info** — type the owner name, pet name, and pick a species (dog / cat / other).
2. **Set constraints** — choose the time available (min), a preferred start time (HH:MM), whether to group by category, and any blackout windows (e.g. `12:00-13:00`).
3. **Add tasks** — for each task give a title, duration, priority, and category, then click **Add task**. Added tasks appear in the "Current tasks" table (clear them with **Clear tasks**).
4. **Generate the schedule** — click **Generate schedule**. PawPal+ sorts by priority, fits tasks into the budget, places them back-to-back around any blackouts, and shows a summary plus a per-task table.
5. **Read the reasoning** — expand **Why this plan?** to see `explain()` output: the chosen order, the per-task rationale, and anything skipped for lack of time.

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or link to a demo video here -->
