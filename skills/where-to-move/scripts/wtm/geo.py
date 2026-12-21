"""Approximate flight time between two capitals."""

import math

EARTH_RADIUS_KM = 6371.0
CRUISE_KMH = 800.0
OVERHEAD_HOURS = 0.5


def haversine_km(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def flight_hours(a, b):
    return haversine_km(a, b) / CRUISE_KMH + OVERHEAD_HOURS
