from .car_rental import CAR_RENTAL_TASKS
from .flight_search import FLIGHT_SEARCH_TASKS
from .hotel_booking import HOTEL_BOOKING_TASKS
from .itinerary import ITINERARY_TASKS
from .price_comparison import PRICE_COMPARISON_TASKS

ALL_TASKS = (
    FLIGHT_SEARCH_TASKS
    + HOTEL_BOOKING_TASKS
    + PRICE_COMPARISON_TASKS
    + ITINERARY_TASKS
    + CAR_RENTAL_TASKS
)

__all__ = [
    "ALL_TASKS",
    "FLIGHT_SEARCH_TASKS",
    "HOTEL_BOOKING_TASKS",
    "PRICE_COMPARISON_TASKS",
    "ITINERARY_TASKS",
    "CAR_RENTAL_TASKS",
]
