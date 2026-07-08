"""Quick unit tests for basic Task and Pet behavior."""

from pawpal_system import Pet, Species, Task


def test_mark_complete_changes_status():
    task = Task("Morning walk", 20)
    assert task.completed is False
    task.mark_complete()
    assert task.completed is True


def test_adding_task_to_pet_increases_task_count():
    pet = Pet("Mochi", Species.DOG)
    assert len(pet.tasks) == 0
    pet.add_task(Task("Feed breakfast", 10))
    assert len(pet.tasks) == 1
