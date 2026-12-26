"""Distance and delivery time."""
import math

# The dataset has no user addresses, so a user's default location is the middle of their
# city (the average position of that city's restaurants). A user can set their own lat/lng.
CITY_CENTERS = {
    "Bengaluru": (12.9680, 77.5871),
    "Mumbai": (19.0590, 72.8782),
    "Delhi": (28.6225, 77.2146),
    "Hyderabad": (17.3892, 78.4804),
    "Pune": (18.5116, 73.8745),
    "Chennai": (13.0689, 80.2747),
}

_CITY_ALIASES = {
    "bangalore": "Bengaluru", "bengaluru": "Bengaluru", "blr": "Bengaluru",
    "bombay": "Mumbai", "mumbai": "Mumbai",
    "delhi": "Delhi", "new delhi": "Delhi", "ncr": "Delhi",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    "pune": "Pune",
    "chennai": "Chennai", "madras": "Chennai",
}


def normalize_city(value: str) -> str | None:
    return _CITY_ALIASES.get((value or "").strip().lower())


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance between two points on the map (haversine formula)."""
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lng2 - lng1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def travel_minutes(km: float) -> int:
    """Our rule (the brief only says 'distance based'): 3 minutes to hand over the food,
    then 2 minutes per km (about 30 km/h in city traffic)."""
    return max(5, round(3 + 2 * km))
