"""Terminal demo for PawPal+ scheduling logic.

Exercises the sorting, filtering, recurring-completion, and conflict-detection
methods added to the Scheduler/Task model. Run with:  python main.py
"""

from datetime import date

from pawpal_system import (
    Category,
    Frequency,
    Owner,
    OwnerPreferences,
    Pet,
    Priority,
    Scheduler,
    Species,
    Task,
)

# Fixed "today" so the recurring due-date output is stable across runs.
TODAY = date(2026, 7, 7)


def line(title: str) -> None:
    print(f"\n=== {title} ===")


def show(tasks) -> None:
    for t in tasks:
        when = t.fixed_time or "any time"
        status = "done" if t.completed else "open"
        due = f", due {t.due_date.isoformat()}" if t.due_date else ""
        print(f"  {when:>8}  {t.title:<16} {t.pet_name:<6} [{status}]{due}")


def main() -> None:
    owner = Owner("Jordan", preferences=OwnerPreferences())
    mochi = Pet("Mochi", Species.DOG)
    rex = Pet("Rex", Species.CAT)
    owner.add_pet(mochi)
    owner.add_pet(rex)
    scheduler = Scheduler(owner.preferences)

    # Add tasks OUT OF ORDER (times not chronological) and across two pets.
    mochi.add_task(Task("Evening walk", 30, Priority.HIGH, Category.WALK,
                        fixed_time="18:00", pet_name="Mochi"))
    mochi.add_task(Task("Morning meds", 5, Priority.HIGH, Category.MEDS,
                        fixed_time="08:00", pet_name="Mochi", frequency=Frequency.DAILY))
    rex.add_task(Task("Litter clean", 10, Priority.MEDIUM, Category.GROOMING,
                    fixed_time="12:00", pet_name="Rex"))
    mochi.add_task(Task("Lunch feeding", 10, Priority.MEDIUM, Category.FEEDING,
                        fixed_time="12:30", pet_name="Mochi"))

    all_tasks = [t for pet in owner.pets for t in pet.tasks]

    line("Tasks as entered (out of order)")
    show(all_tasks)

    # --- Sorting by time -------------------------------------------------------
    line("Sorted by time (Scheduler.sort_by_time)")
    show(scheduler.sort_by_time(all_tasks))

    # --- Filtering by pet / status ---------------------------------------------
    line("Filter: only Mochi's tasks (Scheduler.filter_tasks)")
    show(scheduler.filter_tasks(all_tasks, pet_name="Mochi"))

    line("Filter: only open (not completed) tasks")
    show(scheduler.filter_tasks(all_tasks, completed=False))

    # --- Recurring completion --------------------------------------------------
    line("Complete a DAILY task -> next occurrence auto-created")
    meds = mochi.tasks[1]  # "Morning meds", frequency=DAILY
    print(f"  Completing '{meds.title}' on {TODAY.isoformat()}...")
    upcoming = scheduler.mark_task_complete(mochi, meds, today=TODAY)
    print(f"  New occurrence: '{upcoming.title}' due {upcoming.due_date.isoformat()} "
        f"(completed={upcoming.completed})")

    # --- Conflict detection ----------------------------------------------------
    line("Conflict detection (two tasks at the same time)")
    vet = Task("Vet visit", 30, Priority.HIGH, Category.OTHER,
            fixed_time="12:00", pet_name="Mochi")
    mochi.add_task(vet)  # 12:00 collides with Rex's "Litter clean"
    # Only check open tasks — completed ones (and their next-day copies) shouldn't
    # count against today's plan. Combines filter_tasks with conflict detection.
    conflict_pool = scheduler.filter_tasks(
        [t for pet in owner.pets for t in pet.tasks], completed=False
    )
    warnings = scheduler.detect_time_conflicts(conflict_pool)
    if warnings:
        for w in warnings:
            print(f"  {w}")
    else:
        print("  No time conflicts found.")


if __name__ == "__main__":
    main()
