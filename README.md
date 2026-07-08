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
collected 12 items

test_pawpal.py ............                                              [100%]

============================= 12 passed in 0.09s ==============================
```

## 📐 Smarter Scheduling

| Feature | Method(s) | Notes |
|---------|-----------|-------|
| Task sorting | `Task.priority_score`, `Scheduler.sort_tasks` | Highest priority first, shortest duration breaks ties. With `group_by_category`, categories are ranked by their best member and kept adjacent. |
| Filtering | `Scheduler.fits`, `Scheduler.build_plan` | Greedy: place a task only if it fits the remaining budget, else record it in `DailyPlan.skipped`. |
| Conflict handling | `Scheduler._next_free_start`, `Scheduler.resolve_conflicts` | Tasks are placed back-to-back with no overlap and pushed past any `HH:MM-HH:MM` blackout window. |
| Recurring tasks | `Task.recurring` flag | Modeled on `Task` (daily marker); not yet expanded across days by the scheduler. |

## 📸 Demo Walkthrough

Run `streamlit run app.py`, then:

1. **Enter owner & pet info** — type the owner name, pet name, and pick a species (dog / cat / other).
2. **Set constraints** — choose the time available (min), a preferred start time (HH:MM), whether to group by category, and any blackout windows (e.g. `12:00-13:00`).
3. **Add tasks** — for each task give a title, duration, priority, and category, then click **Add task**. Added tasks appear in the "Current tasks" table (clear them with **Clear tasks**).
4. **Generate the schedule** — click **Generate schedule**. PawPal+ sorts by priority, fits tasks into the budget, places them back-to-back around any blackouts, and shows a summary plus a per-task table.
5. **Read the reasoning** — expand **Why this plan?** to see `explain()` output: the chosen order, the per-task rationale, and anything skipped for lack of time.

**Screenshot or video** *(optional)*: <!-- Insert a screenshot or link to a demo video here -->
