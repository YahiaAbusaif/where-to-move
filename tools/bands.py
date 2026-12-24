"""Print band cut points as percentiles of the imported scores."""
import math

from tools import common
from wtm import constants
from wtm.data import percentile


def lowest_third(values):
    """The value one third of the way up the sorted list."""
    return sorted(values)[math.ceil(len(values) / 3) - 1]


# Scores the justice bands are cut from, with the decimals each one has.
JUSTICE_DECIMALS = {"cpi": 0, "wgi_rule_of_law": 1, "equal_law_index": 3, "voice_score": 1}


# The percentiles each fact is cut at, in the order they are printed, and the constant in wtm.constants
# that holds them. The facts in FLOOR_LIMITS are also cut at FLOOR_PERCENTILE, those in TOP_FIFTH at TOP_PERCENTILE.
BANDS = (
    ("wgi_rule_of_law", "WGI_RL_BANDS", (80, 60, 40, 20)),
    ("political_stability_pct", "STABILITY_BANDS", (60, 30)),
    ("healthcare_index", None, ()),
    ("schools_index", None, ()),
    ("utilities_index", None, ()),
    ("cpi", "CPI_BANDS", (80, 60, 40, 20)),
    ("equal_law_index", "EQUAL_LAW_BANDS", (80, 60, 40, 20)),
    ("voice_score", "VOICE_BANDS", (80, 60, 40, 20)),
)
FLOOR_PERCENTILE = 20
TOP_PERCENTILE = 80


def _values(countries, key):
    return [c["facts"][key]["value"] for c in countries.values()
            if c.get("facts", {}).get(key, {}).get("value") is not None]


def moved(countries):
    """One line for each limit that no longer matches the data."""
    found = []

    def check(name, key, now, cut):
        values = _values(countries, key)
        if not values:
            return
        places = JUSTICE_DECIMALS.get(key, 1)
        new = cut(values, lambda v: round(v, places) if places else int(round(v)))
        if new != now:
            found.append(f"{name}: now {now}, data says {new}")

    for key, name, points in BANDS:
        if name is None:
            continue
        check(name, key, getattr(constants, name),
              lambda values, r, points=points: tuple(r(percentile(values, p)) for p in points))
    for key, now in constants.LOWEST_THIRD.items():
        check(f"LOWEST_THIRD[{key}]", key, now, lambda values, r: r(lowest_third(values)))
    for name, point in (("FLOOR_LIMITS", FLOOR_PERCENTILE), ("TOP_FIFTH", TOP_PERCENTILE)):
        for key, now in getattr(constants, name).items():
            check(f"{name}[{key}]", key, now, lambda values, r, point=point: r(percentile(values, point)))
    return found


def main():
    doc, _ = common.load_data(common.DATA_DIR)
    for key, _, points in BANDS:
        if key in constants.TOP_FIFTH and TOP_PERCENTILE not in points:
            points = (TOP_PERCENTILE, *points)
        if key in constants.FLOOR_LIMITS and FLOOR_PERCENTILE not in points:
            points = (*points, FLOOR_PERCENTILE)
        values = [c["facts"][key]["value"] for c in doc["countries"].values() if key in c.get("facts", {})]
        places = JUSTICE_DECIMALS.get(key, 1)
        cuts = ", ".join(f"p{p}={percentile(values, p):.{places}f}" for p in points)
        if key in JUSTICE_DECIMALS:
            cuts += f", lowest third={lowest_third(values):.{places}f}"
        print(f"{key} (n={len(values)}): {cuts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
