"""where-to-move command line: check-data, person, persona, weights, exclusions, rarity, rank, compare, explain,
what-if, contribute."""

import argparse
import datetime
import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from wtm import contribute, data, people, visa  # noqa: E402
from wtm.compare import comparison_md  # noqa: E402
from wtm.constants import PERSONAS  # noqa: E402
from wtm.explain import explain_md  # noqa: E402
from wtm.knockouts import proposed_exclusions  # noqa: E402
from wtm.persona import build_answers  # noqa: E402
from wtm.pull_request import SendError, send  # noqa: E402
from wtm.rank import NO_COUNTRY, rank, write_outputs  # noqa: E402
from wtm.rarity import rarity, rarity_md  # noqa: E402
from wtm.scoring import live_cost, make_context  # noqa: E402
from wtm.study import prepare  # noqa: E402
from wtm.study_data import merge_facts, merge_schemes, validate_study, validate_study_facts  # noqa: E402
from wtm.validate import CODE_HINTS, validate_answers, validate_live_costs, validate_weights  # noqa: E402
from wtm.weights import propose_weights  # noqa: E402
from wtm.whatif import parse_changes, what_if_md  # noqa: E402

DEFAULT_DATA = pathlib.Path(__file__).resolve().parent.parent / "data"


def _load(data_dir, today):
    countries = data.load_countries(data_dir / "countries.json")
    languages = data.load_languages(data_dir / "languages.json")
    table = data_dir / "visa-matrix.csv"
    matrix = visa.load_visa_matrix(table) if table.exists() else {}
    visa_days = visa.load_visa_days(table) if table.exists() else {}
    meta_path = data_dir / "visa-matrix.meta.json"
    matrix_date = data.load_json(meta_path).get("date", "") if meta_path.exists() else ""
    agreements = _optional_json(data_dir / "free-movement.json") or []
    ctx = make_context(countries, languages, matrix, today, matrix_date, agreements, visa_days)
    study, ctx.schemes, ctx.universities, ctx.groups = _study_files(data_dir)
    ctx.study = study.get("countries", {})
    return ctx


def _study_files(data_dir):
    """study.json, scholarships.json, universities.json and country-groups.json, empty where there is none."""
    return [_optional_json(data_dir / f"{name}.json") or empty for name, empty in (
        ("study", {}), ("scholarships", []), ("universities", {}), ("country-groups", {}))]


def _own_file(args, name, check):
    """(what was read live for this person, whether it is usable). A file that is not there is usable."""
    try:
        found = _optional_json(args.workspace / name)
    except ValueError as e:
        print(f"{name} is not valid JSON: {e}")
        return None, False
    problems = [] if found is None else check(found)
    if problems:
        _report(f"{name} has problems. Fix them and run the command again:", problems)
    return found, not problems


def _load_for_person(args, answers, say_no_table=True, ready=True):
    """The data and what was read live for this person. None when one of their files has problems. `ready` prepares it
    for a person who wants a degree."""
    ctx = _load(args.data_dir, args.today)
    if say_no_table and not ctx.matrix:
        print(visa.NO_TABLE)
    live, usable = _own_file(args, "live-costs.json", lambda found: validate_live_costs(found, ctx.countries))
    if not usable:
        return None
    ctx.live_costs = live or {}
    if answers.get("study"):
        own, usable = _own_file(args, "study-facts.json",
                                lambda found: validate_study_facts(found, ctx.groups, ctx.countries, ctx.languages))
        if not usable:
            return None
        ctx.study = merge_facts(ctx.study, (own or {}).get("countries", {}))
        ctx.schemes = merge_schemes(ctx.schemes, (own or {}).get("scholarships", []))
    return prepare(ctx, answers) if ready else ctx


def _optional_json(path):
    return data.load_json(path) if path.exists() else None


def _report(title, problems):
    print(title)
    for p in problems:
        print(f"- {p}")


def _read_answers(ws):
    path = ws / "answers.json"
    if not path.exists():
        print(f"No answers.json in {ws} yet. Finish the intake first.")
        return None
    try:
        return data.load_json(path)
    except ValueError as e:
        print(f"answers.json is not valid JSON: {e}")
        return None


def _usable(args, answers):
    problems = validate_answers(answers, data.load_countries(args.data_dir / "countries.json"))
    if problems:
        _report("answers.json has problems. Fix them and run the command again:", problems)
    return not problems


def _answers(args):
    answers = _read_answers(args.workspace)
    if answers is None or not _usable(args, answers):
        return None
    return answers


def cmd_check_data(args):
    countries = data.load_countries(args.data_dir / "countries.json")
    languages = data.load_languages(args.data_dir / "languages.json")
    problems = data.validate(countries, languages)
    agreements = _optional_json(args.data_dir / "free-movement.json")
    if agreements is None:
        problems.append("free-movement.json is missing")
    else:
        problems += data.validate_free_movement(agreements, countries)
    problems += validate_study(*_study_files(args.data_dir), countries, languages)
    for p in problems:
        print(p)
    stale = data.stale_facts(countries, args.today)
    print(f"{len(problems)} problems, {len(stale)} stale facts")
    for code, key, date in stale[:50]:
        print(f"stale: {code} {key} {date}")
    return 1 if problems else 0


def cmd_persona(args):
    given = _read_answers(args.workspace)
    if given is None:
        return 1
    if not isinstance(given, dict):
        print("answers.json must hold one JSON object")
        return 1
    personas = data.load_json(args.data_dir / "personas.json")
    try:
        answers, assumed, not_counted = build_answers(args.name, given, personas)
    except ValueError as e:
        print(e)
        return 1
    if not _usable(args, answers):
        return 1
    data.write_text(args.workspace / "answers.json", json.dumps(answers, ensure_ascii=False, indent=2))
    print(f"First look, based on the {personas[args.name]['label']} profile")
    _report("Assumed:", assumed)
    print(f"Not counted: {', '.join(not_counted) or 'nothing'}")
    return 0


def cmd_weights(args):
    answers = _answers(args)
    if answers is None:
        return 1
    try:
        weights, lines = propose_weights(answers)
    except ValueError as e:
        print(e)
        return 1
    data.write_text(args.workspace / "weights.json", json.dumps(weights, indent=2))
    for line in lines:
        print(line)
    return 0


def cmd_exclusions(args):
    answers = _answers(args)
    if answers is None:
        return 1
    countries = data.load_countries(args.data_dir / "countries.json")
    skip = {answers.get("current_country")}
    skip.update(*(answers.get(key, []) for key in ("auto_exclusions_kept", "kept_countries", "blacklist")))
    found = [(c, r) for c, r in proposed_exclusions(countries) if c not in skip]
    if found:
        floor = "lowest fifth of the world on basic services and law"
        counts = Counter(floor if reason.startswith("lowest fifth") else reason for _code, reason in found)
        each = ", ".join(f"{reason} {n}" for reason, n in sorted(counts.items(), key=lambda c: (-c[1], c[0])))
        print(f"Automatic exclusions: {len(found)} ({each})")
    for code, reason in found:
        print(f"{code} {countries[code]['name']}: {reason}")
    if not found:
        print("No automatic exclusions.")
    return 0


def cmd_rarity(args):
    answers = _answers(args)
    ctx = None if answers is None else _load_for_person(args, answers)
    if ctx is None:
        return 1
    result = rarity(
        answers,
        ctx,
        verified=_optional_json(args.workspace / "verified-scores.json"),
        custom=_optional_json(args.workspace / "custom-scores.json"),
    )
    text = rarity_md(result)
    data.write_text(args.workspace / "rarity.md", text)
    print(text)
    return 0


def _weights(ws, answers):
    weights = _optional_json(ws / "weights.json")
    if weights is None:
        print("No weights.json yet. Run the weights command first.")
        return None
    problems = validate_weights(weights, answers)
    if problems:
        _report("weights.json has problems. Fix them and run the command again:", problems)
        return None
    return weights


def cmd_rank(args):
    ws = args.workspace
    answers = _answers(args)
    weights = None if answers is None else _weights(ws, answers)
    ctx = None if weights is None else _load_for_person(args, answers)
    if ctx is None:
        return 1
    verified = _optional_json(ws / "verified-scores.json")
    result = rank(
        answers,
        weights,
        ctx,
        verified=verified,
        custom=_optional_json(ws / "custom-scores.json"),
    )
    write_outputs(result, ws, ctx, answers)
    print(f"Ranked {len(result.ranked)}, removed {len(result.removed)}, not enough data {len(result.no_data)}")
    for i, r in enumerate(result.ranked[:5], 1):
        print(f"{i}. {r.name} {r.total:g}")
    if not result.ranked:
        print(f"{NO_COUNTRY} See ranking.md for what removed them.")
    other = [code for code in ctx.live_costs if live_cost(code, answers, ctx) is None]
    if other:
        print(f"The live cost of {', '.join(other)} was for other answers and is not used")
    scored = [code for code, scores in (verified or {}).items() if "cost" in scores] if answers.get("lifestyle") else []
    if scored:
        print(f"The verified cost score of {', '.join(scored)} is not used: with a lifestyle the cost comes from the "
              "model or from live-costs.json")
    return 0


def cmd_person(args):
    if args.name is None:
        found = people.list_people(args.plan)
        print(f"People: {', '.join(found)}" if found else f"No person yet in {args.plan}")
        if people.has_old_plan(args.plan):
            print(f"A plan of an older version is directly in {args.plan}. It still works from there.")
        return 0
    try:
        folder, new = people.open_person(args.plan, args.name)
    except ValueError as e:
        print(e)
        return 1
    print(f"New folder {folder}" if new else f"{folder} already exists. Make sure it is the same person.")
    return 0


def _compared_codes(args):
    """The codes to compare: --codes, else the first 10 of the ranking. None when there are none."""
    if args.codes is not None:
        codes = [c.strip().upper() for c in args.codes.split(",") if c.strip()]
    else:
        try:
            ranking = _optional_json(args.workspace / "ranking.json")
        except ValueError as e:
            print(f"ranking.json is not valid JSON: {e}")
            return None
        codes = [row["code"] for row in (ranking or {}).get("ranked", [])[:10]]
    if not codes:
        print("No country to compare. Run rank first or pass --codes, for example --codes PT,MY")
        return None
    return codes


def _all_known(codes, ctx):
    unknown = [c for c in codes if c not in ctx.countries]
    for code in unknown:
        hint = f", use {CODE_HINTS[code]}" if code in CODE_HINTS else ""
        print(f"{code!r} is not a country in the data{hint}")
    return not unknown


def cmd_explain(args):
    answers = _answers(args)
    weights = None if answers is None else _weights(args.workspace, answers)
    codes = None if weights is None else _compared_codes(args)
    if codes is None:
        return 1
    ctx = _load_for_person(args, answers)
    if ctx is None or not _all_known(codes, ctx):
        return 1
    print(explain_md(codes, answers, weights, ctx, _optional_json(args.workspace / "verified-scores.json"),
                     _optional_json(args.workspace / "custom-scores.json")))
    return 0


def cmd_what_if(args):
    answers = _answers(args)
    weights = None if answers is None else _weights(args.workspace, answers)
    ctx = None if weights is None else _load_for_person(args, answers, ready=False)
    if ctx is None:
        return 1
    try:
        text = what_if_md(answers, weights, parse_changes(args.set), ctx,
                          data.load_json(args.data_dir / "personas.json") if "persona" in answers else {},
                          _optional_json(args.workspace / "verified-scores.json"),
                          _optional_json(args.workspace / "custom-scores.json"))
    except ValueError as e:
        print(f"The change cannot be used: {e}")
        return 1
    print(text)
    return 0


def cmd_compare(args):
    answers = _answers(args)
    if answers is None:
        return 1
    codes = _compared_codes(args)
    if codes is None:
        return 1
    ctx = _load_for_person(args, answers, say_no_table=False)
    if ctx is None or not _all_known(codes, ctx):
        return 1
    data.write_text(args.workspace / "comparison.md", comparison_md(codes, answers, ctx))
    print(f"Wrote comparison.md for {', '.join(codes)}")
    return 0


CONTRIBUTION = "contribution.json"


def _contribution(args, stored):
    """(country facts, study facts) read live for this person. None when a file has problems."""
    general, usable = _own_file(args, "country-facts.json", lambda found: contribute.validate_country_facts(
        found, stored.countries, stored.languages))
    study, study_usable = _own_file(args, "study-facts.json", lambda found: validate_study_facts(
        found, stored.groups, stored.countries, stored.languages))
    return (general, study) if usable and study_usable else None


def _show_contribution(args, stored, private, homes, sent):
    """Writes contribution.json and prints exactly what is in it. Nothing is sent."""
    path = args.workspace / CONTRIBUTION
    if path.exists():
        path.unlink()  # so that nothing but the table below can be sent
    out = [x.strip() for x in (args.leave_out or "").split(",") if x.strip()]
    out = [x.upper() if x.upper() in stored.countries else x for x in out]
    found = _contribution(args, stored)
    if found is None:
        return 1
    keys = {s["key"] for s in (found[1] or {}).get("scholarships", [])}
    unknown = [x for x in out if x not in stored.countries and x not in keys]
    if unknown:
        print(f"Cannot leave out {', '.join(unknown)}: not a country code and not a scholarship in study-facts.json")
        return 1
    content, skipped = contribute.build(*found, stored, args.today, private, out, [s["content"] for s in sent], homes)
    rows = contribute.rows(content, stored)
    if rows:
        problems = contribute.check_contribution(content, stored, args.today)
        if problems:
            _report("Too much for one contribution. Leave a country out:", problems)
            return 1
        print(contribute.table(rows))
    else:
        print("Nothing to send.")
    if skipped:
        print()
        _report("Stays here:", [f"{where}: {why}" for where, why in skipped])
    if rows:
        data.write_text(path, json.dumps(content, ensure_ascii=False, indent=1) + "\n")
        number = contribute.content_id(content)
        print(f"\nNothing is sent yet. After their yes to exactly this: --pull-request {number} or --issue {number}")
    return 0


def _approved(args, number, stored, private, homes):
    """The content of contribution.json when it is the one that was shown and may go out. None otherwise."""
    if args.leave_out:
        print("Run contribute with --leave-out alone first, show the new table, then send that one")
        return None
    try:
        content = _optional_json(args.workspace / CONTRIBUTION)
    except ValueError:
        content = None
    if content is None:
        print(f"There is no {CONTRIBUTION} to send. Run contribute first and show the table")
        return None
    problems = contribute.check_contribution(content, stored, args.today)
    if not problems and contribute.content_id(content) != number:
        problems = [f"the content is not what was shown under {number}"]
    if not problems:
        problems = [f"{where}: its text repeats something about the person"
                    for where in contribute.private_in(content, private, homes)]
    if problems:
        _report(f"{CONTRIBUTION} is not sent. Run contribute again and show the new table:", problems)
        return None
    return content


def _sent(args, sent, content, how, link):
    """Remembers what went out, so that it is not offered again."""
    number = contribute.content_id(content)
    new = {"id": number, "how": how, "link": link, "date": args.today.isoformat(), "content": content}
    kept = [s for s in sent if (s["id"], s["how"]) != (number, how)]
    data.write_text(args.workspace / "contributed.json", json.dumps([*kept, new], ensure_ascii=False, indent=1) + "\n")


def _send_issue(args, content, sent):
    link, text = contribute.issue_link(content, args.repo)
    if text is not None:
        path = args.workspace / "contribution-issue.txt"
        data.write_text(path, text + "\n")
        print(f"Too long for a link. They open the link, paste the text of {path} into the field Facts, and press Create:")
    else:
        print("They open this link, read it once more, and press Create:")
    print(link)
    _sent(args, sent, content, "issue", f"https://github.com/{args.repo}/issues")
    return 0


def _send_pull_request(args, content, sent):
    try:
        link = send(content, args.repo)
    except SendError as e:
        print(e)
        return 1
    print(f"The pull request: {link}")
    _sent(args, sent, content, "pull request", link)
    return 0


def cmd_contribute(args):
    if not args.workspace.is_dir():
        print(f"There is no folder {args.workspace}")
        return 1
    if not contribute.REPO_RE.fullmatch(args.repo):
        print(f"{args.repo!r} is not a repository. Write it as owner/name")
        return 1
    ctx = _load(args.data_dir, args.today)
    stored = contribute.Stored(ctx.countries, ctx.study, ctx.schemes, ctx.groups, ctx.languages)
    try:
        answers = _optional_json(args.workspace / "answers.json")
        sent = _optional_json(args.workspace / "contributed.json") or []
    except ValueError as e:
        print(f"answers.json or contributed.json is not valid JSON: {e}")
        return 1
    private = contribute.private_values(args.workspace.resolve(), answers)
    homes = contribute.home_names(answers, ctx.countries)
    number = args.issue or args.pull_request
    if number is None:
        return _show_contribution(args, stored, private, homes, sent)
    content = _approved(args, number, stored, private, homes)
    if content is None:
        return 1
    return (_send_issue if args.issue else _send_pull_request)(args, content, sent)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="wtm.py")
    parser.add_argument("--data-dir", type=pathlib.Path, default=DEFAULT_DATA)
    parser.add_argument("--today", type=datetime.date.fromisoformat, default=datetime.date.today())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check-data")
    person = sub.add_parser("person")
    person.add_argument("plan", type=pathlib.Path)
    person.add_argument("name", nargs="?", help="leave it out to list the people")
    persona = sub.add_parser("persona")
    persona.add_argument("name", choices=PERSONAS)
    persona.add_argument("workspace", type=pathlib.Path)
    for name in ("weights", "exclusions", "rarity", "rank"):
        sub.add_parser(name).add_argument("workspace", type=pathlib.Path)
    compare = sub.add_parser("compare")
    compare.add_argument("workspace", type=pathlib.Path)
    compare.add_argument("--codes", help="country codes such as PT,MY, default the first 10 of the ranking")
    explain = sub.add_parser("explain")
    explain.add_argument("workspace", type=pathlib.Path)
    explain.add_argument("--codes", required=True, help="country codes such as PT,EG")
    what_if = sub.add_parser("what-if")
    what_if.add_argument("workspace", type=pathlib.Path)
    what_if.add_argument("--set", action="append", required=True, metavar="ANSWER=VALUE",
                         help="budget_usd=1500 or importance.cost=must, once per change")
    back = sub.add_parser("contribute")
    back.add_argument("workspace", type=pathlib.Path)
    back.add_argument("--leave-out", help="country codes and scholarship keys, such as PT,beta-full")
    back.add_argument("--repo", default=contribute.REPO, help="owner/name, default the repo of the skill")
    way = back.add_mutually_exclusive_group()
    way.add_argument("--issue", metavar="ID", help="the id under the table: print the link of a filled in issue")
    way.add_argument("--pull-request", metavar="ID", help="the id under the table: make a pull request with gh")
    args = parser.parse_args(argv)
    handlers = {
        "check-data": cmd_check_data,
        "person": cmd_person,
        "persona": cmd_persona,
        "weights": cmd_weights,
        "exclusions": cmd_exclusions,
        "rarity": cmd_rarity,
        "rank": cmd_rank,
        "compare": cmd_compare,
        "explain": cmd_explain,
        "what-if": cmd_what_if,
        "contribute": cmd_contribute,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
