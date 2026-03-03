from src.models.task import BenchmarkTask, TaskCategory

from .definitions import ALL_TASKS


class TaskRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, BenchmarkTask] = {t.task_id: t for t in ALL_TASKS}

    @property
    def all_tasks(self) -> list[BenchmarkTask]:
        return list(self._tasks.values())

    def get_task(self, task_id: str) -> BenchmarkTask:
        if task_id not in self._tasks:
            raise KeyError(f"Unknown task ID: {task_id}")
        return self._tasks[task_id]

    def get_by_category(self, category: TaskCategory) -> list[BenchmarkTask]:
        return [t for t in self._tasks.values() if t.category == category]

    def get_by_ids(self, task_ids: list[str]) -> list[BenchmarkTask]:
        tasks = []
        for tid in task_ids:
            tasks.append(self.get_task(tid))
        return tasks

    def list_tasks(self) -> None:
        """Print a formatted list of all tasks to the terminal."""
        current_category = None
        for task in self.all_tasks:
            if task.category != current_category:
                current_category = task.category
                print(f"\n{'=' * 60}")
                print(f"  {current_category.value.upper().replace('_', ' ')}")
                print(f"{'=' * 60}")
            print(
                f"  {task.task_id:<25} {task.difficulty.value:<8} {task.name}"
            )
        print()
        print(f"Total: {len(self._tasks)} tasks")
