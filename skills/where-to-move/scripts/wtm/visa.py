"""Passport to destination entry levels, from the passport-index visa matrix, and free movement."""

import csv

ENTRY_RANK = {
    "own": 0,
    "visa_free": 1,
    "on_arrival": 2,
    "e_visa": 2,
    "visa_required": 3,
    "no_admission": 4,
}

_WORDS = {
    "visa free": "visa_free",
    "-1": "own",
    "eta": "on_arrival",
    "visa on arrival": "on_arrival",
    "e-visa": "e_visa",
    "visa required": "visa_required",
    "no admission": "no_admission",
}

# Best first, used to break ties between passports with the same rank.
_PREFERENCE = ("own", "visa_free", "on_arrival", "e_visa", "visa_required", "no_admission")


NO_TABLE = "No visa table: check entry rules live."


def entry_level(requirement):
    raw = requirement.strip().lower()
    if raw in _WORDS:
        return _WORDS[raw]
    if raw.isdigit():
        return "visa_free"
    raise ValueError(f"Unknown visa requirement: {requirement!r}")


def load_visa_matrix(path):
    matrix = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            matrix[(row["Passport"], row["Destination"])] = entry_level(row["Requirement"])
    return matrix


def load_visa_days(path):
    """Days allowed per (passport, destination). Only the pairs whose requirement is a number of days."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = [(row["Passport"], row["Destination"], row["Requirement"].strip()) for row in csv.DictReader(f)]
    return {(passport, dest): int(raw) for passport, dest, raw in rows if raw.isdigit()}


def best_entry(matrix, passports, dest):
    levels = [matrix[(p, dest)] for p in passports if (p, dest) in matrix]
    if not levels:
        return None
    return min(levels, key=_PREFERENCE.index)


def passport_strength(matrix, passport):
    return sum(
        1
        for (p, _dest), level in matrix.items()
        if p == passport and level in ("visa_free", "on_arrival")
    )


def may_live_in(agreements, passports, dest):
    """True when an agreement lets one of these passports live in another country, dest."""
    return any(
        p != dest and p in agreement["from"] and dest in agreement["to"]
        for agreement in agreements
        for p in passports
    )
