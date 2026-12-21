"""Propose a 100-point split from the person's answers."""

from .constants import CATEGORY_KEYS, IMPORTANCE_SHARES

LABELS = {"must": "must have", "very": "very important", "nice": "nice to have"}
WHY_MOVE = {
    "climate": ("climate", "you move for a better climate"),
    "cost": ("cost", "you move for cheaper living"),
    "services": ("services", "you move for better infrastructure and services"),
    "rule_of_law": ("rule_of_law", "you move for rule of law"),
}
ALL_NONE = "Every category is set to Doesn't matter, so there is nothing to rank by."


def _categories(answers):
    importance = answers.get("importance", {})
    out = [(k, importance.get(k, "none")) for k in CATEGORY_KEYS]
    for c in answers.get("custom_categories", []):
        out.append((f"custom:{c['key']}", c.get("importance", "none")))
    return out


def propose_weights(answers):
    cats = _categories(answers)
    shares = {k: IMPORTANCE_SHARES.get(level, 0) for k, level in cats}
    reasons = {k: [] for k, _ in cats}

    def bonus(key, why):
        if shares.get(key):
            shares[key] += 1
            reasons[key].append(f"+1 because {why}")

    for item in answers.get("why_move", []):
        if item in WHY_MOVE:
            bonus(*WHY_MOVE[item])
    if answers.get("stay") == "over_5y":
        bonus("residence", "you plan to stay over 5 years")
        bonus("citizenship", "you plan to stay over 5 years")
    if answers.get("need_local_job") == "yes":
        bonus("jobs", "you need a local job")

    total = sum(shares.values())
    if total == 0:
        raise ValueError(ALL_NONE)

    raw = {k: shares[k] * 100 / total for k, _ in cats}
    weights = {k: int(raw[k]) for k, _ in cats}
    order = [k for k, _ in cats]
    leftover = 100 - sum(weights.values())
    by_fraction = sorted(order, key=lambda k: (-(raw[k] - weights[k]), order.index(k)))
    for k in by_fraction[:leftover]:
        weights[k] += 1

    levels = dict(cats)
    lines = []
    for k in order:
        if weights[k]:
            detail = ", ".join([LABELS[levels[k]]] + reasons[k])
            lines.append(f"{k}: {weights[k]} ({detail})")
    return weights, lines
