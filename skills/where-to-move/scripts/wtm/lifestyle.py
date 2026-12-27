"""What a way of living costs in one country, from its price levels."""

import math

# USD a month in the United States for one person. The values of each part stand from the lowest to the highest.
# Where each amount comes from: "Lifestyle basket" in data/SOURCES.md.
HOUSING = {"shared_room": 400, "own_room": 650, "own_flat": 1100}
AREA = {"cheapest": 0.8, "ordinary": 1.0, "modern": 1.4}  # times the housing amount
FOOD = {"cook": (380, 60), "mixed": (300, 200), "eat_out": (120, 560)}  # at home, eating out
TRANSPORT = {"public": 70, "taxi": 300, "car": 800}
REST = 830
US_REFERENCE_USD = 2500
# The way of living cost_single_usd stands for.
REFERENCE = {"housing": "own_flat", "area": "ordinary", "food": "mixed", "transport": "public"}
# Eating out is never priced below this share of food at home: the index counts street stalls.
EATING_OUT_FLOOR = 0.6


def complete(lifestyle):
    """All four parts, the reference for those that were not answered."""
    return {part: (lifestyle or {}).get(part) or value for part, value in REFERENCE.items()}


def _rent_level(area, levels):
    """The index is about long-standing residents. Who wants a modern flat rents at the general price level."""
    low, high = sorted((levels["housing"], levels["general"]))
    return {"cheapest": low, "ordinary": math.sqrt(low * high), "modern": high}[area]


def basket(style, levels):
    """USD a month. `levels` holds the prices of general, housing, food, eating_out and transport, United States = 1."""
    home, out = FOOD[style["food"]]
    return (HOUSING[style["housing"]] * AREA[style["area"]] * _rent_level(style["area"], levels)
            + home * levels["food"]
            + out * max(levels["eating_out"], EATING_OUT_FLOOR * levels["food"])
            + TRANSPORT[style["transport"]] * levels["transport"]
            + REST * levels["general"])
