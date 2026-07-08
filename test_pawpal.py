"""Tests for the most important PawPal+ scheduling behaviors."""

from datetime import date

import pytest

from pawpal_system import (
    Category,
    DailyPlan,
    Owner,
    OwnerPreferences,
    Pet,
    Priority,
    ScheduledTask,
    Scheduler,
    Species,
    Task,
)

PLAN_DATE = date(2026, 6, 25)


def make_scheduler(**prefs) -> Scheduler:
    return Scheduler(OwnerPreferences(**prefs))


# --- priority scoring & sorting ------------------------------------------------


def test_priority_score_ranks_high_above_low():
    assert Task("a", 10, Priority.HIGH).priority_score() > Task("b", 10, Priority.LOW).priority_score()


def test_sort_orders_by_priority_then_duration():
    tasks = [
        Task("low", 5, Priority.LOW),
        Task("high-long", 30, Priority.HIGH),
        Task("high-short", 10, Priority.HIGH),
        Task("med", 15, Priority.MEDIUM),
    ]
    ordered = [t.title for t in make_scheduler().sort_tasks(tasks)]
    assert ordered == ["high-short", "high-long", "med", "low"]


def test_group_by_category_keeps_categories_together():
    tasks = [
        Task("walk-1", 20, Priority.HIGH, Category.WALK),
        Task("feed-1", 5, Priority.HIGH, Category.FEEDING),
        Task("walk-2", 10, Priority.LOW, Category.WALK),
    ]
    ordered = [t.title for t in make_scheduler(group_by_category=True).sort_tasks(tasks)]
    # Walk wins the category race (its best member ties feeding on priority but
    # the feeding member is shorter)... feeding's best is 5 min, walk's best is 20,
    # so feeding's category ranks first; both walk tasks stay adjacent.
    assert ordered.index("walk-2") - ordered.index("walk-1") == 1


# --- time budget / filtering ---------------------------------------------------


def test_fits_respects_remaining_budget():
    sched = make_scheduler()
    assert sched.fits(Task("x", 30), remaining=30) is True
    assert sched.fits(Task("x", 31), remaining=30) is False


def test_low_priority_task_skipped_when_time_runs_out():
    prefs_tasks = [
        Task("walk", 30, Priority.HIGH),
        Task("grooming", 40, Priority.LOW),
    ]
    plan = make_scheduler(available_minutes=60).build_plan(prefs_tasks, PLAN_DATE)
    scheduled_titles = [s.task.title for s in plan.scheduled]
    skipped_titles = [t.title for t in plan.skipped]
    assert scheduled_titles == ["walk"]
    assert skipped_titles == ["grooming"]
    assert plan.total_minutes == 30


# --- time slotting & conflicts -------------------------------------------------


def test_tasks_are_placed_back_to_back_without_overlap():
    tasks = [Task("a", 20, Priority.HIGH), Task("b", 10, Priority.HIGH)]
    plan = make_scheduler(preferred_start_time="08:00").build_plan(tasks, PLAN_DATE)
    # Shorter "b" sorts first on the duration tiebreak.
    assert (plan.scheduled[0].start_time, plan.scheduled[0].end_time) == ("08:00", "08:10")
    assert (plan.scheduled[1].start_time, plan.scheduled[1].end_time) == ("08:10", "08:30")


def test_blackout_window_pushes_task_start():
    tasks = [Task("walk", 30, Priority.HIGH)]
    plan = make_scheduler(
        preferred_start_time="08:00",
        blackout_times=["08:10-08:45"],
    ).build_plan(tasks, PLAN_DATE)
    # 08:00-08:30 would overlap the blackout, so it is pushed to start at 08:45.
    assert plan.scheduled[0].start_time == "08:45"
    assert plan.scheduled[0].end_time == "09:15"


def test_resolve_conflicts_removes_overlap():
    sched = make_scheduler()
    raw = [
        ScheduledTask(Task("a", 30, Priority.HIGH), "08:00", "08:30"),
        ScheduledTask(Task("b", 15, Priority.HIGH), "08:00", "08:15"),  # overlaps a
    ]
    resolved = sched.resolve_conflicts(raw)
    assert resolved[0].start_time == "08:00"
    assert resolved[1].start_time == "08:30"  # pushed past a's end


# --- explanation & display -----------------------------------------------------


def test_explain_mentions_scheduled_and_skipped():
    tasks = [Task("walk", 30, Priority.HIGH), Task("spa", 90, Priority.LOW)]
    plan = make_scheduler(available_minutes=60).build_plan(tasks, PLAN_DATE)
    text = plan.explain()
    assert "walk" in text
    assert "Skipped" in text and "spa" in text


def test_to_table_has_one_row_per_scheduled_task():
    tasks = [Task("walk", 30, Priority.HIGH), Task("feed", 10, Priority.HIGH)]
    plan = make_scheduler().build_plan(tasks, PLAN_DATE)
    rows = plan.to_table()
    assert len(rows) == 2
    assert set(rows[0]) == {"Start", "End", "Task", "Duration (min)", "Priority", "Category", "Why"}


# --- owner / pet model ---------------------------------------------------------


def test_add_pet_attaches_to_owner():
    owner = Owner("Jordan")
    owner.add_pet(Pet("Mochi", Species.DOG))
    assert len(owner.pets) == 1
    assert owner.pets[0].name == "Mochi"


def test_empty_task_list_yields_empty_plan():
    plan = make_scheduler().build_plan([], PLAN_DATE)
    assert plan.scheduled == []
    assert plan.total_minutes == 0
