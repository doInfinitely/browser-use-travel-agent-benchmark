import asyncio
import logging

from src.config import settings
from src.models.task import BenchmarkTask
from src.models.result import TaskResult
from src.verifier.judge import ClaudeJudge

from .executor import TaskExecutor

logger = logging.getLogger(__name__)


class BenchmarkRunner:
    """Orchestrates running tasks with bounded concurrency and verifying results."""

    def __init__(self, headless: bool = True) -> None:
        self.headless = headless
        self.judge = ClaudeJudge()

    async def run_task(
        self, task: BenchmarkTask, sem: asyncio.Semaphore
    ) -> TaskResult:
        async with sem:
            executor = TaskExecutor(headless=self.headless)
            logger.info(f"Executing task: {task.task_id} - {task.name}")
            result = await executor.execute(task)

            logger.info(f"Verifying task: {task.task_id}")
            verification = await self.judge.verify(
                task=task,
                screenshot_paths=result.screenshots_paths,
                final_result=result.final_result,
                urls_visited=result.urls_visited,
                errors=result.errors,
            )
            result.verification = verification

            verdict = verification.verdict.value
            score = verification.score
            logger.info(f"Task {task.task_id}: {verdict} (score: {score:.2f})")

            return result

    async def run_tasks(self, tasks: list[BenchmarkTask]) -> list[TaskResult]:
        concurrency = settings.max_concurrency
        logger.info(
            f"Running {len(tasks)} tasks (max {concurrency} concurrent)"
        )
        sem = asyncio.Semaphore(concurrency)
        coros = [self.run_task(task, sem) for task in tasks]
        results = await asyncio.gather(*coros, return_exceptions=True)

        final: list[TaskResult] = []
        for task, result in zip(tasks, results):
            if isinstance(result, Exception):
                logger.error(f"Task {task.task_id} raised exception: {result}")
                continue
            final.append(result)
        return final
