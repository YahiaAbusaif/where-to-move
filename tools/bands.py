"""Print band cut points as percentiles of the imported scores."""
import math

from tools import common


def percentile(values, p):
    ordered = sorted(values)
    index = max(math.ceil(p / 100 * len(ordered)) - 1, 0)
    return ordered[index]


def lowest_third(values):
    """The value one third of the way up the sorted list."""
    return sorted(values)[math.ceil(len(values) / 3) - 1]


# Scores the justice bands are cut from, with the decimals each one has.
JUSTICE_DECIMALS = {"cpi": 0, "wgi_rule_of_law": 1, "equal_law_index": 3, "voice_score": 1}


def main():
    doc, _ = common.load_data(common.DATA_DIR)
    for key, points in (
        ("wgi_rule_of_law", (80, 60, 40, 20)),
        ("political_stability_pct", (60, 30, 20)),
        ("healthcare_index", (20,)),
        ("utilities_index", (20,)),
        ("cpi", (80, 60, 40, 20)),
        ("equal_law_index", (80, 60, 40, 20)),
        ("voice_score", (80, 60, 40, 20)),
    ):
        values = [c["facts"][key]["value"] for c in doc["countries"].values() if key in c.get("facts", {})]
        places = JUSTICE_DECIMALS.get(key, 1)
        cuts = ", ".join(f"p{p}={percentile(values, p):.{places}f}" for p in points)
        if key in JUSTICE_DECIMALS:
            cuts += f", lowest third={lowest_third(values):.{places}f}"
        print(f"{key} (n={len(values)}): {cuts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
