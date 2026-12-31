"""What a plan can send back to the repo: public facts only, in one small file. The same checks are used by the person
who sends it and by the maintainer who gets it."""

import datetime
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass

from .constants import STUDY_SPECS
from .data import ROUTE_NUMBERS, check_facts, months_between
from .study_data import _countries, _schemes

PUBLIC_FACTS = frozenset({
    "business_without_partner", "children_follow", "citizenship_by_birth", "dual_citizenship", "foreign_income_taxed",
    "foreign_property", "income_tax_pct", "naturalization_years", "pr_path", "pr_years", "residence_routes",
    "sales_tax_pct", "spouse_follows"})
PUBLIC_STUDY = frozenset(STUDY_SPECS) - {"equal_treatment"}
PARTS = ("countries", "study", "scholarships")
RECORD = ("value", "date", "source", "tier")
ROUTE = ("type", *ROUTE_NUMBERS, "max_months", "leads_to_pr")
SCHEME = ("key", "name", "hosts", "levels", "open_to", "needs", "funding", "work", "places", "covers", "not_covered",
          "closes_before_start", "conditions", "return_home", "link", "date", "tier")
RENEW_MONTHS = 6
MOST_SOURCE, MOST_TEXT, MOST_FACTS, MOST_KB, MOST_NUMBER = 1500, 600, 200, 64, 10 ** 12
LINK_RE = re.compile(r"https://[^\s<>\"'()\[\]{}|\\^`]+")
MONTH_RE = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")
KEY_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
ODD = (TypeError, ValueError, AttributeError, KeyError, IndexError, OverflowError, RecursionError)


@dataclass
class Stored:
    """The data a contribution is compared with."""
    countries: dict
    study: dict
    schemes: list
    groups: dict
    languages: dict


@dataclass(frozen=True)
class Row:
    """One fact or scholarship of a contribution next to what is on file."""
    where: str
    name: str
    fact: str
    old: object
    new: object
    link: str
    kind: str


def validate_country_facts(found, countries, languages):
    """Problems of country-facts.json, the general facts read live for one person."""
    name = "country-facts.json"
    if not isinstance(found, dict) or set(found) != {"countries"} or not isinstance(found["countries"], dict):
        return [f"{name}: expected one object with countries"]
    problems = []
    for code, country in found["countries"].items():
        if code not in countries:
            problems.append(f"{name}: {code!r} is not a country in the data")
        elif not isinstance(country, dict) or not isinstance(country.get("facts"), dict):
            problems.append(f"{name} {code}: expected an object with facts")
        else:
            problems += [f"{name} {p}" for p in check_facts(code, country["facts"], languages)]
    return problems


def content_id(content):
    """The same for the same content, whatever the order of its keys."""
    text = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()[:12]


def link_of(record):
    """The first https address of a source, or the link of a scholarship. None when there is none."""
    if "link" in record:
        return record["link"]
    found = LINK_RE.search(record["source"])
    return found.group().rstrip(".,;:") if found else None


def _route(route):
    """A route without what is true for one nationality only, and without anything that does not belong in it."""
    out = {"type": route["type"], **{k: route.get(k) for k in ROUTE_NUMBERS}, "leads_to_pr": route["leads_to_pr"]}
    if route.get("max_months") is not None:
        out["max_months"] = route["max_months"]
    return out


def _bare(key, value):
    return [_route(r) for r in value] if key == "residence_routes" and isinstance(value, list) else value


def _same(key, one, two):
    if key == "residence_routes" and isinstance(one, list) and isinstance(two, list):
        one, two = (sorted(json.dumps(r, sort_keys=True) for r in _bare(key, v)) for v in (one, two))
    return one == two


def _undated(scheme):
    return {k: v for k, v in scheme.items() if k in SCHEME and k != "date"}


def _entries(content):
    """(where, country code or None, key, record) of everything in a contribution or in a person's files."""
    for part in PARTS[:2]:
        for code, country in content.get(part, {}).items():
            for key, record in country["facts"].items():
                yield f"{code}.{key}", code, key, record
    for scheme in content.get("scholarships", []):
        yield scheme["key"], None, scheme["key"], scheme


def _on_file(code, key, stored):
    """The stored record of a fact, or the stored scholarship with this key. None when there is none."""
    if code is None:
        return next((s for s in stored.schemes if s["key"] == key), None)
    part = stored.study if key in STUDY_SPECS else stored.countries
    return (part.get(code) or {}).get("facts", {}).get(key)


def _equal(code, key, one, two):
    return _undated(one) == _undated(two) if code is None else _same(key, one["value"], two["value"])


def _kind(code, key, old, new, today):
    """new, changed or confirmed, or None when it tells nothing that is not on file."""
    if old is None:
        return "new"
    if new["date"] < old["date"]:
        return None
    if not _equal(code, key, old, new):
        return "changed"
    return "confirmed" if new["date"] > old["date"] and months_between(old["date"], today) > RENEW_MONTHS else None


# --- the check of a contribution ---

def _strings(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)
    elif isinstance(value, str):
        yield value


def _numbers(value):
    if isinstance(value, (dict, list)):
        for v in value.values() if isinstance(value, dict) else value:
            yield from _numbers(v)
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield value


def _common(where, record, keys, most, today):
    """What is wrong with the parts that facts and scholarships share: text, numbers, date and tier."""
    problems = [f"{where}: unknown part {k}" for k in record if k not in keys]
    texts = list(_strings(record))
    if any("\n" in t or "\r" in t for t in texts):
        problems.append(f"{where}: a text must be one line")
    if any(unicodedata.category(c)[0] == "C" and c not in "\r\n" or unicodedata.category(c) in ("Zl", "Zp")
           for t in texts for c in t):
        problems.append(f"{where}: a text has a control character")
    if any("<" in t for t in texts):
        problems.append(f"{where}: a text has '<'")
    if any(len(t) > most for t in texts):
        problems.append(f"{where}: a text is longer than {most} characters")
    if any(not abs(n) <= MOST_NUMBER for n in _numbers(record)):
        problems.append(f"{where}: a number is too large")
    date = record.get("date")
    if not isinstance(date, str) or not MONTH_RE.fullmatch(date):
        problems.append(f"{where}: date must be YYYY-MM")
    # One day more, because the sender's clock may be ahead of the maintainer's.
    elif date > f"{today + datetime.timedelta(days=1):%Y-%m}":
        problems.append(f"{where}: the date is in the future")
    if record.get("tier") not in ("A", "B"):
        problems.append(f"{where}: tier must be A or B")
    return problems


def _routes(where, routes):
    problems = []
    for i, route in enumerate(routes):
        at = f"{where}[{i}]"
        if "excluded_nationalities" in route:
            problems.append(f"{at}: excluded_nationalities does not belong here")
        problems += [f"{at}: unknown part {k}" for k in route if k not in (*ROUTE, "excluded_nationalities")]
        problems += [f"{at}.{k}: is below 0" for k in ROUTE_NUMBERS if route.get(k) is not None and route[k] < 0]
        if route in routes[:i]:
            problems.append(f"{at}: is there twice")
    return problems


def _check_fact(part, code, key, record, stored, today):
    where = f"{code}.{key}"
    if key not in (PUBLIC_FACTS if part == "countries" else PUBLIC_STUDY):
        return [f"{where}: is not one of the facts that can be sent"]
    if not isinstance(record, dict) or not isinstance(record.get("source"), str):
        return [f"{where}: expected a value, a date, a source and a tier"]
    if part == "study" and record.get("value") is None:
        return [f"{where}: nothing was found"]
    try:
        problems = _common(where, record, RECORD, MOST_SOURCE, today)
        if link_of(record) is None:
            problems.append(f"{where}: the source needs an https link")
        found = {"facts": {key: record}}
        problems += (check_facts(code, found["facts"], stored.languages) if part == "countries"
                     else _countries("study", {code: found}, stored.countries, stored.languages))
        if key == "residence_routes" and not problems:
            problems += _routes(where, record["value"])
    except ODD:
        return [f"{where}: does not have the shape of this fact"]
    return problems


def _check_scheme(scheme, stored, today):
    key = scheme.get("key") if isinstance(scheme, dict) else None
    if not isinstance(key, str) or not KEY_RE.fullmatch(key):
        return ["scholarships: each needs a key of small letters, digits and hyphens"]
    try:
        problems = _common(key, scheme, SCHEME, MOST_TEXT, today) + _schemes("scholarship", [scheme], stored.groups, stored.countries)
        if not LINK_RE.fullmatch(str(scheme.get("link"))):
            problems.append(f"{key}: link must be one https address")
    except ODD:
        return [f"{key}: does not have the shape of a scholarship"]
    return problems


def _check_part(part, countries, stored, today):
    if not isinstance(countries, dict):
        return [f"{part}: expected an object with country codes"]
    problems = []
    for code, country in countries.items():
        if code not in stored.countries:
            problems.append(f"{part}: {code!r} is not a country in the data")
        elif not isinstance(country, dict) or set(country) != {"facts"} or not isinstance(country["facts"], dict):
            problems.append(f"{part} {code}: expected an object with facts and nothing else")
        else:
            for key, record in country["facts"].items():
                problems += _check_fact(part, code, key, record, stored, today)
    return problems


def check_contribution(content, stored, today):
    """What is wrong with a contribution. Whatever a stranger put in it, the answer is a list and never an error."""
    if not isinstance(content, dict):
        return ["expected one JSON object"]
    if set(content) != {"format", *PARTS}:
        odd = sorted({"format", *PARTS} ^ set(content), key=str)
        return [f"expected exactly format, {', '.join(PARTS)}. Unknown or missing: {', '.join(map(repr, odd))}"]
    if content["format"] != 1 or isinstance(content["format"], bool):
        return ["format must be 1"]
    try:
        size = len(json.dumps(content).encode("ascii"))
    except ODD:
        return ["cannot be written as JSON"]
    problems = [f"is larger than {MOST_KB} KB"] if size > MOST_KB * 1024 else []
    for part in PARTS[:2]:
        problems += _check_part(part, content[part], stored, today)
    schemes = content["scholarships"]
    if not isinstance(schemes, list):
        return [*problems, "scholarships: expected a list"]
    for scheme in schemes:
        problems += _check_scheme(scheme, stored, today)
    if not problems:
        keys = [s["key"] for s in schemes]
        problems += [f"{k}: is there twice" for k in sorted({k for k in keys if keys.count(k) > 1})]
    try:
        count = sum(1 for _ in _entries(content))
    except ODD:
        return problems
    if not count:
        problems.append("there is nothing in it")
    if count > MOST_FACTS:
        problems.append(f"has more than {MOST_FACTS} facts")
    return problems


# --- building one ---

def _pattern(private):
    """Finds a name as a whole word, and a number however its thousands are written."""
    parts = []
    for text in private:
        if text.isdigit():
            groups = f"{int(text):,}".split(",")
            parts.append(r"(?<!\d)(?<!\d[,.])" + r"[,.'’\s]?".join(groups) + r"(?!\d|[,.]\d{3}(?!\d))")
        else:
            parts.append(rf"(?<!\w){re.escape(text)}(?!\w)")
    return re.compile("|".join(parts), re.IGNORECASE) if parts else None


def repeats(record, private):
    """Whether a text of the record holds a name or a number of the person."""
    pattern = _pattern(private)
    return pattern is not None and any(pattern.search(unicodedata.normalize("NFC", t)) for t in _strings(record))


def _picked(found, part):
    """The parts of a person's fact file that a contribution knows, as (code, key, record)."""
    for code, country in ((found or {}).get("countries") or {}).items():
        for key, record in country["facts"].items():
            kept = {k: record[k] for k in RECORD}
            if part == "countries" and key in PUBLIC_FACTS:
                kept["value"] = _bare(key, kept["value"])
            yield code, key, kept


def _reason(code, key, record, old, private, problems):
    """Why something new or changed stays out, or None."""
    if problems:
        return problems[0].split(": ", 1)[-1]
    if old is not None and old["tier"] < record["tier"]:
        return "the one on file has a better source"
    if repeats(record, private):
        return "its text repeats something about the person"
    return None


def build(country_facts, study_facts, stored, today, private=(), leave_out=(), sent=()):
    """(the contribution, [(what stayed out, why)]). Facts that say nothing new are not named."""
    content = {"format": 1, "countries": {}, "study": {}, "scholarships": []}
    skipped, before = [], [{(code, key): record for _w, code, key, record in _entries(c)} for c in sent]

    def wanted(code, key, record):
        old = _on_file(code, key, stored)
        if _kind(code, key, old, record, today) is None:
            return False
        return all(_kind(code, key, c[code, key], record, today) == "changed" for c in before if (code, key) in c)

    def take(code, key, record, problems):
        reason = _reason(code, key, record, _on_file(code, key, stored), private, problems)
        if reason:
            skipped.append((key if code is None else f"{code}.{key}", reason))
        return reason is None

    for part, found in (("countries", country_facts), ("study", study_facts)):
        for code, key, record in _picked(found, part):
            if code in leave_out or not wanted(code, key, record):
                continue
            if take(code, key, record, _check_fact(part, code, key, record, stored, today)):
                content[part].setdefault(code, {"facts": {}})["facts"][key] = record
    for own in (study_facts or {}).get("scholarships") or []:
        scheme = {k: own[k] for k in SCHEME if k in own}
        hosts = () if own["hosts"] == "many" else own["hosts"]
        if own["key"] in leave_out or set(hosts) & set(leave_out) or not wanted(None, own["key"], scheme):
            continue
        if take(None, own["key"], scheme, _check_scheme(scheme, stored, today)):
            content["scholarships"].append(scheme)
    content["scholarships"].sort(key=lambda s: s["key"])
    return content, skipped


def rows(content, stored):
    """One row per fact, for the table the person reads and for the maintainer. The content has passed the check."""
    out = []
    for where, code, key, record in _entries(content):
        old = _on_file(code, key, stored)
        kind = "new" if old is None else "confirmed" if _equal(code, key, old, record) else "changed"
        name = record["name"] if code is None else stored.countries[code]["name"]
        before, now = (None if old is None else _undated(old), _undated(record)) if code is None else (
            None if old is None else _bare(key, old["value"]), record["value"])
        out.append(Row(where, name, "scholarship" if code is None else key, before, now, link_of(record), kind))
    return out
