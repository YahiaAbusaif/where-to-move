"""Check the study files: study.json, scholarships.json, universities.json, country-groups.json and a person's
study-facts.json."""

from .constants import AREAS, DEGREES, STUDY_SPECS
from .data import DATE_RE, _check_value, _is_number, check_record

SCHEME_TEXTS = ("key", "name", "covers", "not_covered", "conditions")
# May its holder earn money next to the degree? Null when the page says nothing.
WORK = ("allowed", "limited", "not_allowed", None)
NEEDS = ("min_work_years", "max_age", "field_areas")
OPEN_BY = ("passport", "residence", "either", "both")
OFFERS = ("widely", "some")
MOST_MONTHS = 24


def merge_facts(study, own):
    """The stored facts with those read for this person on top, fact by fact."""
    out = dict(study)
    for code, record in own.items():
        out[code] = {"facts": {**(study.get(code) or {}).get("facts", {}), **record["facts"]}}
    return out


def merge_schemes(stored, own):
    """The stored schemes with those read for this person: one with the same key replaces the stored one."""
    return list({s["key"]: s for s in [*stored, *own]}.values())


def _codes(where, codes, countries):
    if not isinstance(codes, list):
        return [f"{where}: must be a list of country codes"]
    bad = [c for c in codes if c not in countries]
    return [f"{where}: {', '.join(map(repr, bad))} is not a country in the data"] if bad else []


def _teaching(where, value, languages):
    if not isinstance(value, dict) or set(value) != set(DEGREES) or not all(isinstance(v, list) for v in value.values()):
        return [f"{where}: expected a list for each of {' and '.join(DEGREES)}"]
    problems = []
    for degree, entries in value.items():
        for i, entry in enumerate(entries):
            at = f"{where}.{degree}[{i}]"
            if not isinstance(entry, dict) or set(entry) != {"language", "offer", "low", "high"}:
                problems.append(f"{at}: expected language, offer, low and high")
                continue
            low, high = entry["low"], entry["high"]
            if entry["language"] not in languages:
                problems.append(f"{at}: language code {entry['language']!r} is not in languages.json")
            if entry["offer"] not in OFFERS:
                problems.append(f"{at}: offer must be one of {', '.join(OFFERS)}")
            if (low, high) != (None, None) and not (_is_number(low) and _is_number(high) and 0 <= low <= high):
                problems.append(f"{at}: low and high must be USD a year, low first, or both null")
    return problems


def _equal(where, value, countries, languages):
    if not isinstance(value, dict) or set(value) != {"passports", "teaching", "no_limits"}:
        return [f"{where}: expected passports, teaching and no_limits, or null"]
    problems = _codes(f"{where}.passports", value["passports"], countries) if value["passports"] else [
        f"{where}.passports: name at least one passport"]
    free = value["no_limits"]
    if not isinstance(free, bool) and not (isinstance(free, list) and free and set(free) <= set(value["passports"])):
        problems.append(f"{where}.no_limits: must be true, false or a list of some of the passports")
    return problems + _teaching(f"{where}.teaching", value["teaching"], languages)


def _by_degree(where, value, spec):
    if not isinstance(value, dict) or set(value) != set(DEGREES):
        return [f"{where}: expected exactly {' and '.join(DEGREES)}"]
    problems = []
    for degree, number in value.items():
        _check_value(f"{where}.{degree}", number, dict(spec, kind=spec["number"], nullable=True), {}, problems)
    return problems


def _facts(where, country, countries, languages):
    facts = country.get("facts") if isinstance(country, dict) else None
    if not isinstance(facts, dict):
        return [f"{where}: expected an object with facts"]
    problems = []
    for key, record in facts.items():
        at, spec = f"{where}.{key}", STUDY_SPECS.get(key)
        if spec is None:
            problems.append(f"{at}: unknown fact")
            continue
        if not check_record(at, record, problems) or record["value"] is None:
            continue
        value, kind = record["value"], spec["kind"]
        if kind == "teaching":
            problems += _teaching(at, value, languages)
        elif kind == "equal":
            problems += _equal(at, value, countries, languages)
        elif kind == "by_degree":
            problems += _by_degree(at, value, spec)
        else:
            _check_value(at, value, spec, languages, problems)
    return problems


def _countries(name, study, countries, languages):
    if not isinstance(study, dict):
        return [f"{name}: countries must be an object with a country code for each country"]
    problems = []
    for code, country in study.items():
        if code not in countries:
            problems.append(f"{name}: {code!r} is not a country in the data")
        else:
            problems += _facts(f"{name} {code}", country, countries, languages)
    return problems


def _open_to(where, rule, groups, countries):
    if not isinstance(rule, dict) or set(rule) - {"refused"} != {"groups", "add", "except", "by"}:
        return [f"{where}: expected groups, add, except and by, and refused when a passport rules somebody out"]
    problems = [p for name in ("add", "except", "refused")
                for p in _codes(f"{where}.{name}", rule.get(name, []), countries)]
    unknown = [g for g in rule["groups"] if g != "all" and g not in groups]
    if unknown:
        problems.append(f"{where}.groups: {', '.join(map(repr, unknown))} is not in country-groups.json")
    if not rule["groups"] and not rule["add"]:
        problems.append(f"{where}: nobody may apply")
    if rule["by"] not in OPEN_BY:
        problems.append(f"{where}.by: must be one of {', '.join(OPEN_BY)}")
    return problems


def _needs(where, needs):
    if not isinstance(needs, dict) or not set(needs) <= set(NEEDS):
        return [f"{where}: expected some of {', '.join(NEEDS)}"]
    problems = [f"{where}.{k}: must be a number, 0 or more" for k in NEEDS[:2]
                if k in needs and not isinstance(needs[k], dict) and not (_is_number(needs[k]) and needs[k] >= 0)]
    if isinstance(needs.get("min_work_years"), dict):
        problems.append(f"{where}.min_work_years: must be a number, 0 or more")
    ages = needs.get("max_age")
    if isinstance(ages, dict) and not (ages and set(ages) <= set(DEGREES)
                                       and all(_is_number(v) and v >= 0 for v in ages.values())):
        problems.append(f"{where}.max_age: must be a number, or a number for {' and '.join(DEGREES)}")
    if "field_areas" in needs and not (needs["field_areas"] and set(needs["field_areas"]) <= set(AREAS)):
        problems.append(f"{where}.field_areas: must be some of {', '.join(AREAS)}")
    return problems


def _scheme(where, scheme, groups, countries):
    if not isinstance(scheme, dict):
        return [f"{where}: expected an object"]
    problems = [f"{where}: {k} must be text" for k in SCHEME_TEXTS if not (isinstance(scheme.get(k), str) and scheme[k])]
    hosts, closes, places = scheme.get("hosts"), scheme.get("closes_before_start"), scheme.get("places")
    if hosts != "many":
        problems += _codes(f"{where}.hosts", hosts, countries) if hosts else [f"{where}.hosts: name one or write many"]
    if not (isinstance(scheme.get("levels"), list) and scheme["levels"] and set(scheme["levels"]) <= set(DEGREES)):
        problems.append(f"{where}.levels: must be some of {', '.join(DEGREES)}")
    if scheme.get("funding") not in ("full", "partial"):
        problems.append(f"{where}.funding: must be full or partial")
    if closes is not None and not (type(closes) is int and 0 <= closes <= MOST_MONTHS):
        problems.append(f"{where}.closes_before_start: must be 0 to {MOST_MONTHS} whole months, or null")
    if places is not None and not (_is_number(places) and places > 0):
        problems.append(f"{where}.places: must be a number above 0, or null")
    if scheme.get("work") not in WORK:
        problems.append(f"{where}.work: must be allowed, limited or not_allowed, or null when the page says nothing")
    if not isinstance(scheme.get("return_home", False), bool):
        problems.append(f"{where}.return_home: must be true or false")
    if not str(scheme.get("link", "")).startswith("https://"):
        problems.append(f"{where}.link: must start with https://")
    if not DATE_RE.match(str(scheme.get("date"))):
        problems.append(f"{where}.date: must be YYYY-MM")
    if scheme.get("tier") not in ("A", "B", "C"):
        problems.append(f"{where}.tier: must be A, B or C")
    return (problems + _open_to(f"{where}.open_to", scheme.get("open_to"), groups, countries)
            + _needs(f"{where}.needs", scheme.get("needs")))


def _schemes(name, schemes, groups, countries):
    if not isinstance(schemes, list):
        return [f"{name}: expected a list"]
    problems, seen = [], set()
    for i, scheme in enumerate(schemes):
        key = scheme.get("key") if isinstance(scheme, dict) else None
        if key in seen:
            problems.append(f"{name} {key}: the key is there twice")
        seen.add(key)
        problems += _scheme(f"{name} {key or i}", scheme, groups, countries)
    return problems


def _universities(data, countries):
    if not data:
        return []
    width, problems = 2 + len(data["areas"]), []
    for row in data["universities"]:
        where = f"universities.json {row[0]}"
        numbers = row[2:]
        if len(row) != width or row[1] not in countries:
            problems.append(f"{where}: expected a name, a country in the data and {width - 2} numbers")
        elif not any(n is not None for n in numbers) or any(n is not None and not (_is_number(n) and 0 <= n <= 100)
                                                             for n in numbers):
            problems.append(f"{where}: needs at least one share from 0 to 100, the others null")
    return problems


def _groups(groups, countries):
    problems = []
    for key, group in groups.items():
        where = f"country-groups.json {key}"
        problems += _codes(f"{where}.members", group.get("members"), countries)
        if not str(group.get("source", "")).startswith("https://") or not DATE_RE.match(str(group.get("date"))):
            problems.append(f"{where}: needs a source link and a date")
    return problems


def validate_study(study, schemes, universities, groups, countries, languages):
    """Problems of the stored study files. Hosts of a scheme need study facts, or nobody would see it."""
    problems = _countries("study.json", (study or {}).get("countries", {}), countries, languages)
    return (problems + _groups(groups or {}, countries) + _schemes("scholarships.json", schemes or [], groups or {}, countries)
            + _universities(universities, countries))


def validate_study_facts(facts, groups, countries, languages):
    """Problems of study-facts.json, what was read live for one person."""
    if not isinstance(facts, dict) or not set(facts) <= {"countries", "scholarships"}:
        return ["study-facts.json: expected one object with countries, and scholarships when some were found"]
    return (_countries("study-facts.json", facts.get("countries", {}), countries, languages)
            + _schemes("study-facts.json", facts.get("scholarships", []), groups, countries))
