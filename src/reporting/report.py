import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone

from src.config import settings
from src.models.result import (
    BenchmarkReport,
    CategorySummary,
    TaskResult,
    Verdict,
)
from src.models.task import DifficultyLevel, TaskCategory


class ReportGenerator:
    """Aggregates task results into a BenchmarkReport and saves to disk."""

    def build_report(
        self,
        results: list[TaskResult],
        started_at: datetime,
    ) -> BenchmarkReport:
        finished_at = datetime.now(timezone.utc)
        total_duration = (finished_at - started_at).total_seconds()

        category_summaries = self._build_category_summaries(results)
        by_difficulty = self._build_difficulty_scores(results)

        scores = [
            r.verification.score
            for r in results
            if r.verification is not None
        ]
        overall_score = sum(scores) / len(scores) if scores else 0.0

        pass_count = sum(
            1 for r in results
            if r.verification and r.verification.verdict == Verdict.PASS
        )
        pass_rate = pass_count / len(results) if results else 0.0

        report = BenchmarkReport(
            run_id=str(uuid.uuid4())[:8],
            started_at=started_at,
            finished_at=finished_at,
            total_duration_seconds=round(total_duration, 2),
            total_tasks=len(results),
            results=results,
            category_summaries=category_summaries,
            overall_score=round(overall_score, 3),
            pass_rate=round(pass_rate, 3),
            by_difficulty=by_difficulty,
        )

        return report

    def save_report(self, report: BenchmarkReport) -> str:
        settings.ensure_dirs()
        timestamp = report.started_at.strftime("%Y%m%d_%H%M%S")
        filename = f"report_{timestamp}_{report.run_id}.json"
        filepath = settings.reports_dir / filename

        filepath.write_text(
            report.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return str(filepath)

    def _build_category_summaries(
        self, results: list[TaskResult]
    ) -> list[CategorySummary]:
        by_cat: dict[TaskCategory, list[TaskResult]] = defaultdict(list)
        for r in results:
            by_cat[r.task.category].append(r)

        summaries = []
        for cat, cat_results in by_cat.items():
            scores = [
                r.verification.score
                for r in cat_results
                if r.verification
            ]
            passed = sum(
                1 for r in cat_results
                if r.verification and r.verification.verdict == Verdict.PASS
            )
            partial = sum(
                1 for r in cat_results
                if r.verification and r.verification.verdict == Verdict.PARTIAL
            )
            failed = sum(
                1 for r in cat_results
                if r.verification and r.verification.verdict == Verdict.FAIL
            )

            summaries.append(
                CategorySummary(
                    category=cat,
                    total_tasks=len(cat_results),
                    passed=passed,
                    partial=partial,
                    failed=failed,
                    average_score=round(sum(scores) / len(scores), 3) if scores else 0.0,
                )
            )

        return summaries

    def _build_difficulty_scores(
        self, results: list[TaskResult]
    ) -> dict[DifficultyLevel, float]:
        by_diff: dict[DifficultyLevel, list[float]] = defaultdict(list)
        for r in results:
            if r.verification:
                by_diff[r.task.difficulty].append(r.verification.score)

        return {
            diff: round(sum(scores) / len(scores), 3)
            for diff, scores in by_diff.items()
            if scores
        }
