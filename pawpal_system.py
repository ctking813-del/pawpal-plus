"""PawPal+ domain model and scheduling logic.

Defines the owner/pet/task model and the Scheduler that turns tasks plus
owner preferences into a DailyPlan. Mirrors diagrams/uml.mmd.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from enum import Enum


def _to_minutes(hhmm: str) -> int:
    """'08:30' -> 510 (minutes since midnight)."""
    hours, minutes = hhmm.split(":")
    return int(hours) * 60 + int(minutes)


def _to_hhmm(total_minutes: int) -> str:
    """510 -> '08:30' (wraps within a single day)."""
    total_minutes %= 24 * 60
    return f"{total_minutes // 60:02d}:{total_minutes % 60:02d}"


def _parse_blackout(window: str) -> tuple[int, int]:
    """'12:00-13:00' -> (720, 780) in minutes since midnight."""
    start, end = window.split("-")
    return _to_minutes(start.strip()), _to_minutes(end.strip())


class Species(Enum):
    DOG = "dog"
    CAT = "cat"
    OTHER = "other"


class Priority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Category(Enum):
    WALK = "walk"
    FEEDING = "feeding"
    MEDS = "meds"
    ENRICHMENT = "enrichment"
    GROOMING = "grooming"
    OTHER = "other"


class Frequency(Enum):
    """How often a task repeats across days (distinct from intra-day recurrence)."""

    NONE = "none"
    DAILY = "daily"
    WEEKLY = "weekly"


@dataclass
class OwnerPreferences:
    """Constraints the scheduler must respect."""

    available_minutes: int = 120
    preferred_start_time: str = "08:00"
    blackout_times: list[str] = field(default_factory=list)
    group_by_category: bool = False


@dataclass
class Pet:
    name: str
    species: Species = Species.DOG
    breed: str = ""
    age_years: int = 0
    care_notes: list[str] = field(default_factory=list)
    tasks: list[Task] = field(default_factory=list)

    def add_task(self, task: Task) -> None:
        """Attach a care task to this pet."""
        self.tasks.append(task)


@dataclass
class Owner:
    name: str
    preferences: OwnerPreferences = field(default_factory=OwnerPreferences)
    pets: list[Pet] = field(default_factory=list)

    def add_pet(self, pet: Pet) -> None:
        """Attach a pet to this owner."""
        self.pets.append(pet)


def collect_tasks(
    owner: Owner,
    pet_names: list[str] | None = None,
    include_completed: bool = False,
) -> list[Task]:
    """Gather tasks across an owner's pets, filtered by pet and status.

    ``pet_names=None`` includes every pet; otherwise only pets whose name is in
    the list. Completed tasks are dropped unless ``include_completed`` is set.
    """
    selected: list[Task] = []
    for pet in owner.pets:
        if pet_names is not None and pet.name not in pet_names:
            continue
        for task in pet.tasks:
            if not include_completed and task.completed:
                continue
            selected.append(task)
    return selected


@dataclass
class Task:
    title: str
    duration_minutes: int
    priority: Priority = Priority.MEDIUM
    category: Category = Category.OTHER
    recurring: bool = False
    interval_hours: float = 0.0
    fixed_time: str = ""
    notes: str = ""
    completed: bool = False
    pet_name: str = ""
    frequency: Frequency = Frequency.NONE
    due_date: date | None = None

    def priority_score(self) -> int:
        """Numeric weight for sorting (higher = more important)."""
        return {Priority.LOW: 1, Priority.MEDIUM: 2, Priority.HIGH: 3}[self.priority]

    def mark_complete(self) -> None:
        """Mark this task as done."""
        self.completed = True

    def next_occurrence(self, today: date | None = None) -> Task | None:
        """Return the next occurrence of a daily/weekly task, or ``None``.

        The new task is a fresh, incomplete copy whose ``due_date`` is advanced
        from ``today`` using ``timedelta`` — one day for DAILY, one week for
        WEEKLY. One-off tasks (Frequency.NONE) don't repeat, so this returns
        ``None`` for them.
        """
        step = {
            Frequency.DAILY: timedelta(days=1),
            Frequency.WEEKLY: timedelta(weeks=1),
        }.get(self.frequency)
        if step is None:
            return None
        base = today if today is not None else date.today()
        return replace(self, completed=False, due_date=base + step)


@dataclass
class ScheduledTask:
    """A task placed in a time slot, with the reason it was chosen."""

    task: Task
    start_time: str
    end_time: str
    reason: str = ""


@dataclass
class DailyPlan:
    plan_date: date
    scheduled: list[ScheduledTask] = field(default_factory=list)
    skipped: list[Task] = field(default_factory=list)
    total_minutes: int = 0
    conflicts: list[str] = field(default_factory=list)

    def explain(self) -> str:
        """Human-readable summary of why the plan looks the way it does."""
        lines = [f"Daily plan for {self.plan_date.isoformat()}:"]
        if self.scheduled:
            for item in self.scheduled:
                lines.append(
                    f"  {item.start_time} — {item.task.title} "
                    f"({item.task.duration_minutes} min) "
                    f"[priority: {item.task.priority.value}] — {item.reason}"
                )
        else:
            lines.append("  (nothing scheduled)")
        lines.append(f"Total scheduled time: {self.total_minutes} min.")
        if self.skipped:
            skipped_titles = ", ".join(t.title for t in self.skipped)
            lines.append(f"Skipped (no time left): {skipped_titles}.")
        if self.conflicts:
            lines.append("Conflicts:")
            lines.extend(f"  - {note}" for note in self.conflicts)
        return "\n".join(lines)

    def to_table(self) -> list[dict]:
        """Rows for display in Streamlit (st.table)."""
        return [
            {
                "Start": item.start_time,
                "End": item.end_time,
                "Task": item.task.title,
                "Duration (min)": item.task.duration_minutes,
                "Priority": item.task.priority.value,
                "Category": item.task.category.value,
                "Why": item.reason,
            }
            for item in self.scheduled
        ]


@dataclass
class Scheduler:
    """Builds a DailyPlan from tasks while respecting owner preferences."""

    preferences: OwnerPreferences

    def sort_tasks(self, tasks: list[Task]) -> list[Task]:
        """Order tasks for scheduling.

        Time-anchored tasks (those with a ``fixed_time``) come first in
        chronological order — they are appointments that must land at a set
        time. Remaining flexible tasks follow, ordered by highest priority then
        shortest duration (and grouped by category when requested).
        """
        timed = sorted(
            (t for t in tasks if t.fixed_time),
            key=lambda t: _to_minutes(t.fixed_time),
        )
        flexible = [t for t in tasks if not t.fixed_time]
        return timed + self._sort_flexible(flexible)

    def _sort_flexible(self, tasks: list[Task]) -> list[Task]:
        """Order tasks with no fixed time by priority, duration, and category."""

        def base_key(task: Task) -> tuple[int, int]:
            # Negative score => higher priority sorts first; shorter duration wins ties.
            return (-task.priority_score(), task.duration_minutes)

        if not self.preferences.group_by_category:
            return sorted(tasks, key=base_key)

        # Rank categories by their best (highest-priority, shortest) member,
        # then order tasks within each category by the same key.
        best_in_category: dict[Category, tuple[int, int]] = {}
        for task in tasks:
            key = base_key(task)
            if task.category not in best_in_category or key < best_in_category[task.category]:
                best_in_category[task.category] = key

        return sorted(
            tasks,
            key=lambda t: (best_in_category[t.category], t.category.value, base_key(t)),
        )

    def fits(self, task: Task, remaining: int) -> bool:
        """True if the task fits in the remaining time budget."""
        return task.duration_minutes <= remaining

    def sort_by_time(self, tasks: list[Task]) -> list[Task]:
        """Return tasks ordered by their ``fixed_time`` attribute.

        Tasks with no fixed time sort to the end (treated as "any time"), so a
        caller can list the day's appointments in chronological order.
        """
        end_of_day = 24 * 60
        return sorted(
            tasks,
            key=lambda t: _to_minutes(t.fixed_time) if t.fixed_time else end_of_day,
        )

    def filter_tasks(
        self,
        tasks: list[Task],
        completed: bool | None = None,
        pet_name: str | None = None,
    ) -> list[Task]:
        """Filter tasks by completion status and/or pet name.

        Each criterion is optional: pass ``completed=False`` for only-open tasks,
        ``pet_name="Mochi"`` for one pet, or both. ``None`` means "don't filter
        on this".
        """
        result = tasks
        if completed is not None:
            result = [t for t in result if t.completed == completed]
        if pet_name is not None:
            result = [t for t in result if t.pet_name == pet_name]
        return list(result)

    def mark_task_complete(
        self, pet: Pet, task: Task, today: date | None = None
    ) -> Task | None:
        """Mark ``task`` done and auto-queue its next occurrence on ``pet``.

        For a daily/weekly task this appends a fresh occurrence (with an advanced
        ``due_date``) to the pet's task list and returns it; for a one-off task it
        just marks it complete and returns ``None``.
        """
        task.mark_complete()
        upcoming = task.next_occurrence(today)
        if upcoming is not None:
            pet.add_task(upcoming)
        return upcoming

    def detect_time_conflicts(self, tasks: list[Task]) -> list[str]:
        """Lightweight check for tasks booked at the same clock time.

        Returns a list of warning strings (never raises) so the caller can print
        them and keep going. Groups tasks by exact ``fixed_time`` and warns on any
        time claimed by more than one task, naming the pets involved.
        """
        by_time: dict[str, list[Task]] = {}
        for task in tasks:
            if task.fixed_time:
                by_time.setdefault(task.fixed_time, []).append(task)

        warnings: list[str] = []
        for time_str, group in sorted(by_time.items()):
            if len(group) > 1:
                labels = ", ".join(
                    f"{t.title} ({t.pet_name or 'unassigned'})" for t in group
                )
                warnings.append(f"Warning: {len(group)} tasks share {time_str} - {labels}.")
        return warnings

    def expand_recurring(self, tasks: list[Task]) -> list[Task]:
        """Turn recurring tasks into individual time-anchored occurrences.

        A task with ``recurring`` and a positive ``interval_hours`` (e.g. meds
        every 8h) becomes several one-off tasks spaced by that interval, each
        with a ``fixed_time``, starting from its own ``fixed_time`` or the
        owner's preferred start. Tasks that don't recur pass through unchanged.
        """
        expanded: list[Task] = []
        for task in tasks:
            if not (task.recurring and task.interval_hours > 0):
                expanded.append(task)
                continue

            step = max(1, round(task.interval_hours * 60))
            start = _to_minutes(task.fixed_time or self.preferences.preferred_start_time)
            # Collect start times through the end of the day (cap to stay safe).
            starts = []
            minute = start
            while minute < 24 * 60 and len(starts) < 24:
                starts.append(minute)
                minute += step

            for index, occurrence in enumerate(starts, start=1):
                title = task.title if len(starts) == 1 else f"{task.title} #{index}"
                expanded.append(
                    replace(
                        task,
                        title=title,
                        fixed_time=_to_hhmm(occurrence),
                        recurring=False,
                        interval_hours=0.0,
                    )
                )
        return expanded

    def _next_free_start(self, start: int, duration: int) -> int:
        """Push ``start`` forward so [start, start+duration) clears all blackouts."""
        blackouts = sorted(_parse_blackout(w) for w in self.preferences.blackout_times)
        moved = True
        while moved:
            moved = False
            for b_start, b_end in blackouts:
                # Overlap if the task starts before the blackout ends and ends after it begins.
                if start < b_end and start + duration > b_start:
                    start = b_end
                    moved = True
        return start

    def resolve_conflicts(
        self, scheduled: list[ScheduledTask]
    ) -> list[ScheduledTask]:
        """Re-sequence placed tasks so no two time slots overlap.

        Tasks are kept in their given order; each one starts no earlier than the
        previous task's end and is pushed past any blackout window.
        """
        resolved: list[ScheduledTask] = []
        cursor = 0
        for item in scheduled:
            duration = item.task.duration_minutes
            start = max(_to_minutes(item.start_time), cursor)
            start = self._next_free_start(start, duration)
            end = start + duration
            resolved.append(
                ScheduledTask(
                    task=item.task,
                    start_time=_to_hhmm(start),
                    end_time=_to_hhmm(end),
                    reason=item.reason,
                )
            )
            cursor = end
        return resolved

    def detect_conflicts(self, scheduled: list[ScheduledTask]) -> list[str]:
        """Report scheduling problems for a placed list of tasks.

        Flags (a) any two slots that still overlap and (b) any time-anchored
        task that could not start at its requested ``fixed_time`` — e.g. because
        an earlier task ran long or a blackout window got in the way.
        """
        conflicts: list[str] = []
        for earlier, later in zip(scheduled, scheduled[1:]):
            if _to_minutes(later.start_time) < _to_minutes(earlier.end_time):
                conflicts.append(
                    f"{later.task.title} ({later.start_time}) overlaps "
                    f"{earlier.task.title} (ends {earlier.end_time})."
                )
        for item in scheduled:
            if item.task.fixed_time and item.start_time != item.task.fixed_time:
                conflicts.append(
                    f"{item.task.title} could not start at its fixed time "
                    f"{item.task.fixed_time} — moved to {item.start_time}."
                )
        return conflicts

    def build_plan(self, tasks: list[Task], plan_date: date) -> DailyPlan:
        """Select, order, and time-slot tasks into a DailyPlan.

        Greedy strategy: drop completed tasks, expand recurring ones into their
        occurrences, then take tasks in order and place each as long as it fits
        the remaining time budget; otherwise record it as skipped. Time-anchored
        tasks are placed at their requested time when possible.
        """
        active = [t for t in tasks if not t.completed]
        ordered = self.sort_tasks(self.expand_recurring(active))
        remaining = self.preferences.available_minutes
        cursor = _to_minutes(self.preferences.preferred_start_time)

        scheduled: list[ScheduledTask] = []
        skipped: list[Task] = []
        for task in ordered:
            if not self.fits(task, remaining):
                skipped.append(task)
                continue
            # A fixed-time task starts no earlier than its requested time; a
            # flexible one starts at the running cursor. Either way, blackouts
            # push it forward.
            earliest = max(cursor, _to_minutes(task.fixed_time)) if task.fixed_time else cursor
            start = self._next_free_start(earliest, task.duration_minutes)
            end = start + task.duration_minutes
            scheduled.append(
                ScheduledTask(
                    task=task,
                    start_time=_to_hhmm(start),
                    end_time=_to_hhmm(end),
                    reason=(
                        f"{task.priority.value.capitalize()} priority "
                        f"({task.duration_minutes} min) — fits the remaining "
                        f"{remaining} min budget."
                    ),
                )
            )
            cursor = end
            remaining -= task.duration_minutes

        scheduled = self.resolve_conflicts(scheduled)
        return DailyPlan(
            plan_date=plan_date,
            scheduled=scheduled,
            skipped=skipped,
            total_minutes=sum(s.task.duration_minutes for s in scheduled),
            conflicts=self.detect_conflicts(scheduled),
        )
