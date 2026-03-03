import asyncio
import base64
import logging
import time
from datetime import datetime, timezone

from browser_use import Agent, Browser, AgentHistoryList

from src.config import settings
from src.models.task import BenchmarkTask
from src.models.result import TaskResult

logger = logging.getLogger(__name__)


class TaskExecutor:
    """Executes a single benchmark task using a browser-use Agent."""

    def __init__(self, headless: bool = True) -> None:
        self.headless = headless

    async def execute(self, task: BenchmarkTask) -> TaskResult:
        max_steps = task.max_steps or settings.max_steps
        timeout = task.timeout_seconds or settings.task_timeout
        started_at = datetime.now(timezone.utc)
        start_time = time.monotonic()

        urls_visited: list[str] = []
        screenshot_paths: list[str] = []
        errors: list[str] = []
        final_result: str | None = None
        timed_out = False

        browser = Browser(headless=self.headless)

        try:
            agent = Agent(
                task=task.description,
                browser=browser,
            )

            history: AgentHistoryList | None = None
            try:
                history = await asyncio.wait_for(
                    agent.run(max_steps=max_steps),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                timed_out = True
                logger.warning(f"Task {task.task_id} timed out after {timeout}s")
                if hasattr(agent, "state") and hasattr(agent.state, "history"):
                    history = agent.state.history

            if history is not None:
                final_result = history.final_result()
                urls_visited = [u for u in history.urls() if u is not None]
                errors = [e for e in history.errors() if e is not None]
                screenshot_paths = self._save_screenshots(history, task.task_id)

        except Exception as e:
            logger.error(f"Task {task.task_id} failed with error: {e}")
            errors.append(str(e))
        finally:
            await browser.stop()

        elapsed = time.monotonic() - start_time
        finished_at = datetime.now(timezone.utc)

        return TaskResult(
            task=task,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=round(elapsed, 2),
            urls_visited=urls_visited,
            final_result=final_result,
            screenshots_paths=screenshot_paths,
            errors=errors,
            timed_out=timed_out,
        )

    def _save_screenshots(
        self, history: AgentHistoryList, task_id: str
    ) -> list[str]:
        """Extract and save screenshots from agent history."""
        settings.ensure_dirs()
        task_dir = settings.screenshots_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)

        paths: list[str] = []

        # Use the built-in screenshots() method which returns base64 strings
        all_screenshots = history.screenshots()
        for step, screenshot_b64 in enumerate(all_screenshots):
            if screenshot_b64 is None:
                continue
            file_path = task_dir / f"step_{step:03d}.png"
            try:
                img_data = base64.b64decode(screenshot_b64)
                file_path.write_bytes(img_data)
                paths.append(str(file_path))
            except Exception as e:
                logger.warning(f"Failed to save screenshot at step {step}: {e}")

        return paths
