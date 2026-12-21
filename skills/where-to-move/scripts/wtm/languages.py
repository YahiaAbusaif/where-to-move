"""How usable or learnable a country's languages are for a person."""


def _main_languages(country_langs):
    return [c for c in country_langs if c.get("official") or c.get("share", 0) >= 0.5]


def _pair_score(person_lang, country_langs, languages):
    best = 0
    for c in country_langs:
        if c["code"] == person_lang:
            if c.get("official") and c.get("share", 0) >= 0.5:
                return 10
            if c.get("share", 0) >= 0.4:
                best = max(best, 8)
    mine = languages.get(person_lang)
    if mine is None:
        return best
    for c in _main_languages(country_langs):
        theirs = languages.get(c["code"])
        if theirs is None or c["code"] == person_lang:
            continue
        if theirs["branch"] == mine["branch"]:
            best = max(best, 6)
        elif theirs["script"] == mine["script"]:
            best = max(best, 3)
    return best


def language_score(person_langs, country_langs, languages):
    return max((_pair_score(p, country_langs, languages) for p in person_langs), default=0)


def target_score(target, country_langs, languages):
    main = _main_languages(country_langs)
    if target.startswith("branch:"):
        branch = target.split(":", 1)[1]
        official = [c for c in country_langs if c.get("official")]
        if any(languages.get(c["code"], {}).get("branch") == branch for c in official):
            return 10
        if any(languages.get(c["code"], {}).get("branch") == branch for c in main):
            return 6
        return 0
    if any(c["code"] == target and (c.get("official") or c.get("share", 0) >= 0.5) for c in country_langs):
        return 10
    wanted = languages.get(target)
    if wanted and any(languages.get(c["code"], {}).get("branch") == wanted["branch"] for c in main):
        return 6
    return 0
