from enum import Enum

from pydantic import BaseModel


class TaskCategory(str, Enum):
    FLIGHT_SEARCH = "flight_search"
    HOTEL_BOOKING = "hotel_booking"
    PRICE_COMPARISON = "price_comparison"
    ITINERARY = "itinerary"
    CAR_RENTAL = "car_rental"


class DifficultyLevel(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class ExpectedOutcome(BaseModel):
    """Defines what the verifier should check for."""

    description: str
    criteria: list[str]


class BenchmarkTask(BaseModel):
    """A single benchmark task to be executed by the browser-use agent."""

    task_id: str
    name: str
    description: str
    category: TaskCategory
    difficulty: DifficultyLevel
    start_url: str
    expected_outcome: ExpectedOutcome
    max_steps: int | None = None
    timeout_seconds: int | None = None
