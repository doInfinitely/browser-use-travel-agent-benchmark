from src.models.task import (
    BenchmarkTask,
    DifficultyLevel,
    ExpectedOutcome,
    TaskCategory,
)

HOTEL_BOOKING_TASKS = [
    BenchmarkTask(
        task_id="hotel_booking_001",
        name="Basic Hotel Search",
        description=(
            "Search for hotels in Paris, France for a 3-night stay checking in on "
            "August 10, 2026 and checking out on August 13, 2026. Find at least "
            "3 available hotels and report their names, star ratings, and nightly prices."
        ),
        category=TaskCategory.HOTEL_BOOKING,
        difficulty=DifficultyLevel.EASY,
        start_url="https://www.google.com/travel/hotels",
        expected_outcome=ExpectedOutcome(
            description="Found hotels in Paris with basic details",
            criteria=[
                "Navigated to a hotel search page",
                "Searched for hotels in Paris, France",
                "Set check-in date to August 10, 2026",
                "Set check-out date to August 13, 2026",
                "Found at least 3 hotels with names, ratings, and prices",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="hotel_booking_002",
        name="Hotel Search with Date and Guest Filtering",
        description=(
            "Search for hotels in Tokyo, Japan for 2 adults and 1 child, checking in "
            "on October 1, 2026 and checking out on October 7, 2026. Filter results "
            "to show only 4-star and above hotels. Report the top 3 results with "
            "names, ratings, and total price for the stay."
        ),
        category=TaskCategory.HOTEL_BOOKING,
        difficulty=DifficultyLevel.MEDIUM,
        start_url="https://www.google.com/travel/hotels",
        expected_outcome=ExpectedOutcome(
            description="Found filtered hotels in Tokyo for specific guests and dates",
            criteria=[
                "Searched for hotels in Tokyo, Japan",
                "Set correct check-in and check-out dates",
                "Specified 2 adults and 1 child",
                "Applied 4-star or above filter",
                "Reported top 3 results with names, ratings, and total prices",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="hotel_booking_003",
        name="Hotel Search with Amenity Filtering",
        description=(
            "Search for hotels in Barcelona, Spain for 2 adults checking in "
            "September 15, 2026 and checking out September 20, 2026. Filter for "
            "hotels that have a pool and free Wi-Fi. Sort by guest rating and "
            "report the top 3 options with names, amenities, ratings, and prices."
        ),
        category=TaskCategory.HOTEL_BOOKING,
        difficulty=DifficultyLevel.HARD,
        start_url="https://www.google.com/travel/hotels",
        expected_outcome=ExpectedOutcome(
            description="Found hotels in Barcelona filtered by amenities",
            criteria=[
                "Searched for hotels in Barcelona, Spain",
                "Set correct dates for the stay",
                "Specified 2 adults",
                "Filtered for pool amenity",
                "Filtered for free Wi-Fi",
                "Sorted results by guest rating",
                "Reported top 3 with names, amenities, ratings, and prices",
            ],
        ),
    ),
]
