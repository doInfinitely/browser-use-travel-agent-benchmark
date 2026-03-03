from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from .task import BenchmarkTask, DifficultyLevel, TaskCategory


class Verdict(str, Enum):
    PASS = "pass"
    PARTIAL = "partial"
    FAIL = "fail"


class CriterionResult(BaseModel):
    criterion: str
    met: bool
    reasoning: str


class VerificationResult(BaseModel):
    verdict: Verdict
    score: float = Field(ge=0.0, le=1.0)
    reasoning: str
    criteria_results: list[CriterionResult]


class TaskResult(BaseModel):
    task: BenchmarkTask
    started_at: datetime
    finished_at: datetime
    duration_seconds: float
    urls_visited: list[str]
    final_result: str | None = None
    screenshots_paths: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    timed_out: bool = False
    verification: VerificationResult | None = None


class CategorySummary(BaseModel):
    category: TaskCategory
    total_tasks: int
    passed: int
    partial: int
    failed: int
    average_score: float


class BenchmarkReport(BaseModel):
    run_id: str
    started_at: datetime
    finished_at: datetime
    total_duration_seconds: float
    total_tasks: int
    results: list[TaskResult]
    category_summaries: list[CategorySummary]
    overall_score: float
    pass_rate: float
    by_difficulty: dict[DifficultyLevel, float] = Field(default_factory=dict)
