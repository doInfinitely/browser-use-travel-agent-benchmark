from src.models.task import (
    BenchmarkTask,
    DifficultyLevel,
    ExpectedOutcome,
    TaskCategory,
)

PRICE_COMPARISON_TASKS = [
    BenchmarkTask(
        task_id="price_comparison_001",
        name="Compare Flight Prices Across Sources",
        description=(
            "Compare prices for a one-way flight from Chicago (ORD) to Miami (MIA) "
            "on July 20, 2026. Check prices on Google Flights and at least one "
            "other travel site (e.g., Kayak, Skyscanner). Report the cheapest "
            "option found on each site with airline, times, and price."
        ),
        category=TaskCategory.PRICE_COMPARISON,
        difficulty=DifficultyLevel.MEDIUM,
        start_url="https://www.google.com/travel/flights",
        expected_outcome=ExpectedOutcome(
            description="Compared flight prices across multiple sources",
            criteria=[
                "Searched for ORD to MIA flights on July 20, 2026 on Google Flights",
                "Found at least one flight result on Google Flights",
                "Navigated to at least one other travel site",
                "Searched for the same route and date on the second site",
                "Reported cheapest option from each site with airline, times, and price",
            ],
        ),
    ),
    BenchmarkTask(
        task_id="price_comparison_002",
        name="Compare Hotel Prices Across Sources",
        description=(
            "Compare prices for a 2-night hotel stay in Manhattan, New York "
            "checking in November 1, 2026 and checking out November 3, 2026. "
            "Pick a specific well-known hotel (e.g., a Hilton or Marriott property) "
            "and compare its price on Google Hotels vs the hotel's direct website. "
            "Report the price found on each source."
        ),
        category=TaskCategory.PRICE_COMPARISON,
        difficulty=DifficultyLevel.HARD,
        start_url="https://www.google.com/travel/hotels",
        expected_outcome=ExpectedOutcome(
            description="Compared hotel prices between aggregator and direct booking",
            criteria=[
                "Searched for hotels in Manhattan for the specified dates",
                "Identified a specific well-known hotel property",
                "Found the price on Google Hotels",
                "Navigated to the hotel's direct website or booking page",
                "Found the price on the direct site for the same dates",
                "Reported both prices for comparison",
            ],
        ),
    ),
]
