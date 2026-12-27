"""The date a person wants to have moved by. It never changes a score: the route screen checks it live."""

import datetime
import re

MOVE_BY = re.compile(r"(\d{4})-(\d{2})(?:-(\d{2}))?")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")


def last_day(move_by):
    """The last day of "2027-06" or "2027-06-15". ValueError when it is neither."""
    found = MOVE_BY.fullmatch(move_by) if isinstance(move_by, str) else None
    if not found:
        raise ValueError(move_by)
    year, month, day = (int(x) if x else None for x in found.groups())
    if day:
        return datetime.date(year, month, day)
    first = datetime.date(year, month, 1)
    return (first + datetime.timedelta(days=31)).replace(day=1) - datetime.timedelta(days=1)


def deadline(answers):
    """The month or day they want to be there by, for a degree the month it starts. None when open or not asked."""
    return (answers.get("study") or {}).get("start") or answers.get("move_by")


def _fixed_words(answers):
    return {True: ", the date is fixed", False: ", you would wait for a better option"}.get(answers.get("date_fixed"), "")


def time_lines(answers, today):
    """The line of ranking.md, none when they were not asked."""
    start = (answers.get("study") or {}).get("start")
    if start:
        end = last_day(start)
        words = f"{MONTHS[end.month - 1]} {end.year}"
        if end < today:
            return [f"Time: {words} is already past. Which date holds now?"]
        return [f"Time: starts {words}{_fixed_words(answers)}. Closing dates and permits are checked live."]
    if "move_by" not in answers:
        return []
    move_by = answers["move_by"]
    if move_by is None:
        return ["Time: open."]
    end = last_day(move_by)
    words = f"{end.day if len(move_by) > 7 else ''} {MONTHS[end.month - 1]} {end.year}".strip()
    if end < today:
        return [f"Time: {words} is already past. Which date holds now?"]
    return [f"Time: by {words}{_fixed_words(answers)}. How long each permit takes is checked in the route screen, it does not change "
            "this ranking."]
