"""Tests for the most important PawPal+ scheduling behaviors."""

from datetime import date

import pytest

from pawpal_system import (
    Category,
    DailyPlan,
    Frequency,
    Owner,
    OwnerPreferences,
    Pet,
    Priority,
    ScheduledTask,
    Scheduler,
    Species,
    Task,
    collect_tasks,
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


# --- sorting by time -----------------------------------------------------------


def test_fixed_time_tasks_lead_in_chronological_order():
    tasks = [
        Task("flex", 10, Priority.HIGH),
        Task("noon-appt", 10, Priority.LOW, fixed_time="12:00"),
        Task("morning-appt", 10, Priority.LOW, fixed_time="09:00"),
    ]
    ordered = [t.title for t in make_scheduler().sort_tasks(tasks)]
    assert ordered == ["morning-appt", "noon-appt", "flex"]


def test_fixed_time_task_is_placed_at_its_time():
    tasks = [Task("vet", 30, Priority.HIGH, fixed_time="14:00")]
    plan = make_scheduler(preferred_start_time="08:00").build_plan(tasks, PLAN_DATE)
    assert (plan.scheduled[0].start_time, plan.scheduled[0].end_time) == ("14:00", "14:30")
    assert plan.conflicts == []


# --- filtering by pet / status -------------------------------------------------


def test_collect_tasks_filters_completed_by_default():
    pet = Pet("Mochi", Species.DOG)
    pet.add_task(Task("walk", 20))
    done = Task("feed", 10)
    done.mark_complete()
    pet.add_task(done)
    owner = Owner("Jordan", pets=[pet])

    assert [t.title for t in collect_tasks(owner)] == ["walk"]
    assert {t.title for t in collect_tasks(owner, include_completed=True)} == {"walk", "feed"}


def test_collect_tasks_filters_by_pet_name():
    dog = Pet("Mochi", Species.DOG)
    dog.add_task(Task("walk", 20))
    cat = Pet("Rex", Species.CAT)
    cat.add_task(Task("litter", 5))
    owner = Owner("Jordan", pets=[dog, cat])

    assert [t.title for t in collect_tasks(owner, pet_names=["Mochi"])] == ["walk"]


def test_build_plan_skips_completed_tasks():
    done = Task("walk", 20, Priority.HIGH)
    done.mark_complete()
    plan = make_scheduler().build_plan([done, Task("feed", 10, Priority.HIGH)], PLAN_DATE)
    assert [s.task.title for s in plan.scheduled] == ["feed"]


# --- recurring tasks -----------------------------------------------------------


def test_recurring_task_expands_into_spaced_occurrences():
    meds = Task("meds", 5, Priority.HIGH, recurring=True, interval_hours=8, fixed_time="08:00")
    expanded = make_scheduler().expand_recurring([meds])
    times = [t.fixed_time for t in expanded]
    assert times == ["08:00", "16:00"]
    assert all(not t.recurring for t in expanded)


def test_non_recurring_task_passes_through_expand():
    task = Task("walk", 20)
    assert make_scheduler().expand_recurring([task]) == [task]


# --- conflict detection --------------------------------------------------------


def _double_booked_plan() -> DailyPlan:
    # Two appointments that overlap: the 09:30 grooming can't fit before the
    # vet (09:00-10:00) finishes, so it gets pushed and flagged.
    tasks = [
        Task("vet", 60, Priority.HIGH, fixed_time="09:00"),
        Task("grooming", 30, Priority.HIGH, fixed_time="09:30"),
    ]
    return make_scheduler(preferred_start_time="08:00").build_plan(tasks, PLAN_DATE)


def test_conflict_reported_when_fixed_time_cannot_be_honored():
    plan = _double_booked_plan()
    assert plan.conflicts
    assert any("grooming" in note and "09:30" in note for note in plan.conflicts)


def test_explain_lists_conflicts():
    assert "Conflicts:" in _double_booked_plan().explain()


# --- sort_by_time --------------------------------------------------------------


def test_sort_by_time_orders_by_fixed_time_untimed_last():
    tasks = [
        Task("noon", 10, fixed_time="12:00"),
        Task("flex", 10),
        Task("dawn", 10, fixed_time="06:00"),
    ]
    ordered = [t.title for t in make_scheduler().sort_by_time(tasks)]
    assert ordered == ["dawn", "noon", "flex"]


# --- filter_tasks --------------------------------------------------------------


def test_filter_tasks_by_completion_status():
    done = Task("a", 10)
    done.mark_complete()
    tasks = [done, Task("b", 10)]
    assert [t.title for t in make_scheduler().filter_tasks(tasks, completed=False)] == ["b"]
    assert [t.title for t in make_scheduler().filter_tasks(tasks, completed=True)] == ["a"]


def test_filter_tasks_by_pet_name():
    tasks = [Task("walk", 10, pet_name="Mochi"), Task("litter", 5, pet_name="Rex")]
    assert [t.title for t in make_scheduler().filter_tasks(tasks, pet_name="Rex")] == ["litter"]


# --- recurring completion (timedelta) ------------------------------------------


def test_daily_task_next_occurrence_is_tomorrow():
    task = Task("meds", 5, frequency=Frequency.DAILY)
    nxt = task.next_occurrence(today=date(2026, 7, 7))
    assert nxt is not None
    assert nxt.due_date == date(2026, 7, 8)
    assert nxt.completed is False


def test_weekly_task_next_occurrence_is_next_week():
    task = Task("bath", 30, frequency=Frequency.WEEKLY)
    assert task.next_occurrence(today=date(2026, 7, 7)).due_date == date(2026, 7, 14)


def test_one_off_task_has_no_next_occurrence():
    assert Task("walk", 20).next_occurrence(today=date(2026, 7, 7)) is None


def test_mark_task_complete_appends_next_occurrence_to_pet():
    pet = Pet("Mochi", Species.DOG)
    meds = Task("meds", 5, frequency=Frequency.DAILY, pet_name="Mochi")
    pet.add_task(meds)
    upcoming = make_scheduler().mark_task_complete(pet, meds, today=date(2026, 7, 7))

    assert meds.completed is True
    assert upcoming in pet.tasks
    assert upcoming.due_date == date(2026, 7, 8)
    assert len(pet.tasks) == 2


def test_mark_task_complete_one_off_adds_nothing():
    pet = Pet("Mochi", Species.DOG)
    walk = Task("walk", 20, pet_name="Mochi")
    pet.add_task(walk)
    assert make_scheduler().mark_task_complete(pet, walk) is None
    assert len(pet.tasks) == 1


# --- detect_time_conflicts -----------------------------------------------------


def test_detect_time_conflicts_flags_same_time_tasks():
    tasks = [
        Task("vet", 30, fixed_time="12:00", pet_name="Mochi"),
        Task("litter", 10, fixed_time="12:00", pet_name="Rex"),
        Task("walk", 20, fixed_time="08:00", pet_name="Mochi"),
    ]
    warnings = make_scheduler().detect_time_conflicts(tasks)
    assert len(warnings) == 1
    assert "12:00" in warnings[0]
    assert "Mochi" in warnings[0] and "Rex" in warnings[0]


def test_detect_time_conflicts_quiet_when_no_overlap():
    tasks = [
        Task("vet", 30, fixed_time="12:00"),
        Task("walk", 20, fixed_time="08:00"),
    ]
    assert make_scheduler().detect_time_conflicts(tasks) == []


# --- edge cases ----------------------------------------------------------------


def test_sort_by_time_is_stable_for_equal_times():
    # Two appointments at the same clock time keep their insertion order — the
    # sort key ties, and Python's sort is stable. Pins the tiebreak so a future
    # refactor can't silently reorder same-time tasks.
    tasks = [
        Task("first-09", 10, fixed_time="09:00"),
        Task("second-09", 10, fixed_time="09:00"),
    ]
    ordered = [t.title for t in make_scheduler().sort_by_time(tasks)]
    assert ordered == ["first-09", "second-09"]


def test_detect_time_conflicts_misses_overlapping_but_unequal_times():
    # KNOWN LIMITATION: detect_time_conflicts groups by the *exact* fixed_time
    # string, so a 30-min task at 12:00 overlapping one starting 12:15 is NOT
    # flagged. This test documents that gap so a behavior change is deliberate.
    tasks = [
        Task("vet", 30, fixed_time="12:00"),
        Task("grooming", 10, fixed_time="12:15"),
    ]
    assert make_scheduler().detect_time_conflicts(tasks) == []


def test_build_plan_catches_overlap_that_string_check_misses():
    # The greedy planner DOES catch the same overlap: it can't honor grooming's
    # 12:15 fixed time (vet runs 12:00-12:30), so it flags a conflict. Contrast
    # with the string-only detect_time_conflicts above.
    tasks = [
        Task("vet", 30, Priority.HIGH, fixed_time="12:00"),
        Task("grooming", 10, Priority.HIGH, fixed_time="12:15"),
    ]
    plan = make_scheduler(preferred_start_time="08:00").build_plan(tasks, PLAN_DATE)
    assert any("grooming" in note and "12:15" in note for note in plan.conflicts)


def test_expand_recurring_keeps_frequency_on_each_occurrence():
    # A task can carry BOTH an intra-day interval and an across-day frequency.
    # expand_recurring fans out the interval but preserves frequency on every
    # copy, so each expanded occurrence would still re-queue via mark_complete.
    meds = Task(
        "meds", 5, Priority.HIGH,
        recurring=True, interval_hours=8, fixed_time="08:00",
        frequency=Frequency.DAILY,
    )
    expanded = make_scheduler().expand_recurring([meds])
    assert len(expanded) == 2
    assert all(t.frequency is Frequency.DAILY for t in expanded)


def test_expand_recurring_caps_occurrences_at_24():
    # A tiny interval would produce 32 slots between 08:00 and midnight; the
    # loop caps output at 24 to stay safe. Pins the cap so it isn't crossed
    # silently.
    meds = Task("meds", 1, recurring=True, interval_hours=0.5, fixed_time="08:00")
    expanded = make_scheduler().expand_recurring([meds])
    assert len(expanded) == 24


def test_next_occurrence_advances_from_today_not_prior_due_date():
    # next_occurrence advances from `today`, not the task's own due_date. So a
    # task already dated in the future still yields today+1 — completing the
    # same daily task twice in one day does NOT skip ahead two days.
    task = Task("meds", 5, frequency=Frequency.DAILY)
    first = task.next_occurrence(today=date(2026, 7, 7))
    second = first.next_occurrence(today=date(2026, 7, 7))
    assert first.due_date == date(2026, 7, 8)
    assert second.due_date == date(2026, 7, 8)


def test_task_exactly_filling_budget_is_scheduled():
    # fits() uses <=, so a task whose duration equals the remaining budget is
    # placed, not skipped — a classic off-by-one boundary.
    plan = make_scheduler(available_minutes=30).build_plan(
        [Task("walk", 30, Priority.HIGH)], PLAN_DATE
    )
    assert [s.task.title for s in plan.scheduled] == ["walk"]
    assert plan.skipped == []
