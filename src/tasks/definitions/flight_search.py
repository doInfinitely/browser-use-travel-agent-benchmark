from src.models.task import (
    BenchmarkTask,
    DifficultyLevel,
    ExpectedOutcome,
    TaskCategory,
)

FLIGHT_SEARCH_TASKS = [
    BenchmarkTask(
        task_id="flight_search_001",
        name="Basic One-Way Flight Search",
        description=(
            "Search for a one-way flight from San Francisco (SFO) to New York (JFK) "
            "departing on July 15, 2026. Find at least one available flight and report "
            "the airline, departure time, arrival time, and price."
        ),
        category=TaskCategory.FLIGHT_SEARCH,
        difficulty=DifficultyLevel.EASY,
        start_url="https://www.google.com/travel/flights",
        expected_outcome=ExpectedOutcome(
            description="Successfully found one-way flights from SFO to JFK",
            criteria=[
                "Navigated to a flight search page",
                "Entered departure city as San Francisco or SFO",
                "Entered arrival city as New York or JFK",
                "Set the departure date to July 15, 2026",
                "Selected one-way trip",
                "Found at least one flight result with airline, times, and price",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="flight_search_002",
        name="Round-Trip Flight with Filters",
        description=(
            "Search for a round-trip flight from Los Angeles (LAX) to London (LHR) "
            "departing August 1, 2026 and returning August 15, 2026. Filter results "
            "to show only nonstop flights. Report the cheapest nonstop option with "
            "airline, times, and total price."
        ),
        category=TaskCategory.FLIGHT_SEARCH,
        difficulty=DifficultyLevel.MEDIUM,
        start_url="https://www.google.com/travel/flights",
        expected_outcome=ExpectedOutcome(
            description="Found filtered round-trip nonstop flights from LAX to LHR",
            criteria=[
                "Navigated to a flight search page",
                "Entered LAX as departure and LHR as arrival",
                "Set round-trip dates (Aug 1 - Aug 15, 2026)",
                "Applied nonstop filter",
                "Identified the cheapest nonstop option",
                "Reported airline, departure/arrival times, and total price",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="flight_search_003",
        name="Multi-City Flight Search",
        description=(
            "Search for a multi-city flight itinerary: "
            "1) New York (JFK) to Paris (CDG) on September 1, 2026, "
            "2) Paris (CDG) to Rome (FCO) on September 5, 2026, "
            "3) Rome (FCO) to New York (JFK) on September 10, 2026. "
            "Report available options with airlines and prices for each leg."
        ),
        category=TaskCategory.FLIGHT_SEARCH,
        difficulty=DifficultyLevel.HARD,
        start_url="https://www.google.com/travel/flights",
        expected_outcome=ExpectedOutcome(
            description="Found multi-city flight options for a 3-leg itinerary",
            criteria=[
                "Navigated to a flight search page and selected multi-city option",
                "Entered all three flight legs with correct cities",
                "Set correct dates for each leg",
                "Found at least one complete multi-city itinerary",
                "Reported airlines and prices for the itinerary",
            ],
        ),
    ),
]
