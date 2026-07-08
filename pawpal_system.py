"""PawPal+ domain model and scheduling logic.

Defines the owner/pet/task model and the Scheduler that turns tasks plus
owner preferences into a DailyPlan. Mirrors diagrams/uml.mmd.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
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


@dataclass
class Task:
    title: str
    duration_minutes: int
    priority: Priority = Priority.MEDIUM
    category: Category = Category.OTHER
    recurring: bool = False
    notes: str = ""
    completed: bool = False

    def priority_score(self) -> int:
        """Numeric weight for sorting (higher = more important)."""
        return {Priority.LOW: 1, Priority.MEDIUM: 2, Priority.HIGH: 3}[self.priority]

    def mark_complete(self) -> None:
        """Mark this task as done."""
        self.completed = True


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
        """Order tasks: highest priority first, then shortest duration.

        If ``group_by_category`` is set, tasks of the same category are kept
        together while still respecting the priority ordering within a group.
        """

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

    def build_plan(self, tasks: list[Task], plan_date: date) -> DailyPlan:
        """Select, order, and time-slot tasks into a DailyPlan.

        Greedy strategy: take tasks in priority order and place each one as long
        as it fits the remaining time budget; otherwise record it as skipped.
        """
        ordered = self.sort_tasks(tasks)
        remaining = self.preferences.available_minutes
        cursor = _to_minutes(self.preferences.preferred_start_time)

        scheduled: list[ScheduledTask] = []
        skipped: list[Task] = []
        for task in ordered:
            if not self.fits(task, remaining):
                skipped.append(task)
                continue
            start = self._next_free_start(cursor, task.duration_minutes)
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
        )
