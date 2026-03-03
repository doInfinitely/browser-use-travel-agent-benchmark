from src.models.task import (
    BenchmarkTask,
    DifficultyLevel,
    ExpectedOutcome,
    TaskCategory,
)

ITINERARY_TASKS = [
    BenchmarkTask(
        task_id="itinerary_001",
        name="Single-City Day Plan",
        description=(
            "Plan a one-day tourist itinerary in Rome, Italy. Search for the top "
            "attractions, find their opening hours and admission prices, and create "
            "a day plan that includes at least 4 attractions with a logical route. "
            "Include a lunch recommendation near one of the attractions."
        ),
        category=TaskCategory.ITINERARY,
        difficulty=DifficultyLevel.MEDIUM,
        start_url="https://www.google.com",
        expected_outcome=ExpectedOutcome(
            description="Created a structured day plan for Rome with real data",
            criteria=[
                "Searched for top tourist attractions in Rome",
                "Found opening hours for at least 3 attractions",
                "Found admission prices for at least 3 attractions",
                "Created an itinerary with at least 4 attractions",
                "Included a restaurant/lunch recommendation",
                "Presented a logical day plan with timing",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="itinerary_002",
        name="Multi-City Trip Plan",
        description=(
            "Plan a 5-day trip covering Barcelona and Madrid, Spain. For each city, "
            "find: 1) a hotel under $200/night, 2) top 3 must-see attractions, "
            "3) a recommended restaurant. Also find transportation between the "
            "two cities (train or flight) with schedule and price. Present a "
            "day-by-day itinerary."
        ),
        category=TaskCategory.ITINERARY,
        difficulty=DifficultyLevel.HARD,
        start_url="https://www.google.com",
        expected_outcome=ExpectedOutcome(
            description="Created a multi-city trip plan with hotels, attractions, and transport",
            criteria=[
                "Found hotel options under $200/night for Barcelona",
                "Found hotel options under $200/night for Madrid",
                "Identified top attractions for both cities",
                "Found restaurant recommendations for both cities",
                "Researched transportation between Barcelona and Madrid",
                "Presented a day-by-day itinerary covering both cities",
            ],
        ),
    ),
]
