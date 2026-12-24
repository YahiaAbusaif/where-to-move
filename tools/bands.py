"""Print band cut points as percentiles of the imported scores."""
import math

from tools import common


def percentile(values, p):
    ordered = sorted(values)
    index = max(math.ceil(p / 100 * len(ordered)) - 1, 0)
    return ordered[index]


def main():
    doc, _ = common.load_data(common.DATA_DIR)
    for key, points in (
        ("wgi_rule_of_law", (80, 60, 40, 20)),
        ("political_stability_pct", (60, 30, 20)),
        ("healthcare_index", (20,)),
        ("utilities_index", (20,)),
    ):
        values = [c["facts"][key]["value"] for c in doc["countries"].values() if key in c.get("facts", {})]
        cuts = ", ".join(f"p{p}={percentile(values, p):.1f}" for p in points)
        print(f"{key} (n={len(values)}): {cuts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
