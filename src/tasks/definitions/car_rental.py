from src.models.task import (
    BenchmarkTask,
    DifficultyLevel,
    ExpectedOutcome,
    TaskCategory,
)

CAR_RENTAL_TASKS = [
    BenchmarkTask(
        task_id="car_rental_001",
        name="Basic Car Rental Search",
        description=(
            "Search for a car rental at Los Angeles International Airport (LAX) "
            "picking up on August 5, 2026 and returning on August 10, 2026. "
            "Find at least 3 available options and report the rental company, "
            "car type, and total price for each."
        ),
        category=TaskCategory.CAR_RENTAL,
        difficulty=DifficultyLevel.EASY,
        start_url="https://www.kayak.com/cars",
        expected_outcome=ExpectedOutcome(
            description="Found car rental options at LAX",
            criteria=[
                "Navigated to a car rental search page",
                "Set pickup location to LAX or Los Angeles Airport",
                "Set pickup date to August 5, 2026",
                "Set return date to August 10, 2026",
                "Found at least 3 rental options",
                "Reported rental company, car type, and price for each",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="car_rental_002",
        name="Car Rental with Specific Requirements",
        description=(
            "Search for an SUV rental in Denver, Colorado picking up on September 1, "
            "2026 and returning on September 7, 2026. The rental must include "
            "unlimited mileage. Filter or search specifically for SUVs. Report "
            "the top 3 cheapest SUV options with company, specific model if "
            "available, mileage policy, and total price."
        ),
        category=TaskCategory.CAR_RENTAL,
        difficulty=DifficultyLevel.MEDIUM,
        start_url="https://www.kayak.com/cars",
        expected_outcome=ExpectedOutcome(
            description="Found SUV rentals in Denver with specific requirements",
            criteria=[
                "Navigated to a car rental search page",
                "Set pickup location to Denver, Colorado",
                "Set correct pickup and return dates",
                "Filtered for SUV vehicle type",
                "Found options with unlimited mileage",
                "Reported top 3 cheapest SUVs with company, model, mileage policy, and price",
            ],
        ),
    ),
]
