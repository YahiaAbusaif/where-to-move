"""Refresh the imported facts with one command and say what changed.

All work happens in a temporary copy of the data folder. The files are copied
back at the end, so a run that fails or is stopped leaves no half written data.
"""

import argparse
import contextlib
import datetime
import importlib.util
import io
import os
import pathlib
import shutil
import sys
import tempfile
from unittest import mock

from tools import bands, common, coverage, status
from tools.importers import oecd, owid, worldbank
from wtm import data

# The order matters: a later source replaces what an earlier one wrote (OECD tax).
STEPS = ("worldbank", "owid", "oecd")
IMPORTERS = {"worldbank": worldbank, "owid": owid, "oecd": oecd}
LOG = "refresh-log.md"
LOG_HEADER = "Every run of `python -m tools.refresh` that was not a dry run, oldest first.\n"
GLOBALCIT_VERSION = "3.1"
BY_HAND = f"""Commands run from the repo root, with python3 (python on Windows).
- Visa table (skills/where-to-move/data/visa-matrix.csv and visa-matrix.meta.json): see "Refresh the visa matrix" in skills/where-to-move/references/maintaining-data.md.
- Free movement (skills/where-to-move/data/free-movement.json): see "Refresh free movement" in the same file.
- Study facts and scholarships (skills/where-to-move/data/study.json, scholarships.json, country-groups.json, universities.json): see "Yearly refresh" in the same file, steps 7 and 8.
- Family citizenship: GLOBALCIT Citizenship Law Dataset, v{GLOBALCIT_VERSION} is in the data. If a newer one is out: Create the research/ folder if it is missing (it is not in the repo), download the zip in a browser from https://hdl.handle.net/1814/73190, save it as research/globalcit.zip, run `python3 -m tools.importers.globalcit research/globalcit.zip`, then `python3 -m tools.status`.
- Researched facts and hand filled gaps: research batches, see skills/where-to-move/references/refreshing-a-country.md and skills/where-to-move/references/research-rubric.md."""

def owns(step, key, record):
    """True when this step's importer is the one that writes such a record."""
    if key not in common.IMPORTED_KEYS:
        return False
    source = str(record.get("source", ""))
    if step == "owid":
        return "via Our World in Data" in source
    if step == "oecd":
        return source.startswith("OECD Global Revenue Statistics")
    if source.startswith("Model: "):
        price_levels = ("PA.NUS.PRVT.PP", worldbank.GDP_USD, worldbank.ICP_URL)
        return any(mark in source for mark in price_levels)
    return any(source.startswith(f"World Bank {code}") for code in worldbank.INDICATORS)


def _records(doc):
    return {(code, key): record for code, country in doc["countries"].items()
            for key, record in country.get("facts", {}).items()}


def _clean(text, stage):
    """The log is committed: no folder of this computer goes into it."""
    for folder, name in ((stage, "data"), (common.REPO, "repo"), (pathlib.Path.home(), "~")):
        for spelled in (str(folder).replace("\\", "\\\\"), str(folder), folder.as_posix()):
            text = text.replace(spelled, name)
    return " ".join(text.split())


def _import(name, stage, errors):
    """Run one importer on the staged data. Returns the (code, key) pairs it
    wrote, or None when it failed and its changes were put back."""
    before = {f: (stage / f).read_bytes() for f in ("countries.json", "languages.json")}
    written = set()
    merge = common.merge

    def recording(doc, languages, batch, owner):
        result = merge(doc, languages, batch, owner)
        if not result[2]:
            written.update((code, key) for code, entry in batch["countries"].items()
                           for key in entry.get("facts", {}))
        return result

    print(f"== {name}")
    try:
        with mock.patch.object(common, "DATA_DIR", stage), \
                mock.patch.object(common, "merge", recording):
            result = IMPORTERS[name].main()
        problem = f"returned {result}" if result else None
    except Exception as error:
        problem = f"{type(error).__name__}: {error}"
    if problem is None:
        return written
    for file, body in before.items():
        (stage / file).write_bytes(body)
    errors.append(f"{name}: {_clean(problem, stage)}")
    print(f"{name} failed, its old values stay: {problem}")
    return None


def _keep_later_sources(stage, old, written):
    """A source that failed or was left out keeps its values, also where an
    earlier source wrote its own over them."""
    doc, languages = common.load_data(stage)
    restored = False
    for i, step in enumerate(STEPS):
        if written.get(step) is not None:
            continue
        earlier = set().union(*(written.get(s) or set() for s in STEPS[:i]))
        for code, key in earlier:
            record = old.get((code, key))
            if record is not None and owns(step, key, record):
                doc["countries"][code]["facts"][key] = record
                restored = True
    if restored:
        common.write_data(stage, doc, languages)


def _check_data(stage, today):
    spec = importlib.util.spec_from_file_location("wtm_cli", common.SCRIPTS / "wtm.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    return cli.main(["--data-dir", str(stage), "--today", today.isoformat(), "check-data"])


def _changes(old, new):
    """{fact: ["PT 1 -> 2", ...]} for every value that differs."""
    out = {}
    for code, key in sorted(set(old) | set(new)):
        was, now = (r.get((code, key)) for r in (old, new))
        was, now = ("none" if r is None else status._value(r["value"]) for r in (was, now))
        if was != now:
            out.setdefault(key, []).append(f"{code} {was} -> {now}")
    return out


def _change_lines(changes):
    return [f"- {key} ({len(found)}): {', '.join(found)}" for key, found in sorted(changes.items())]


def _not_renewed(new, written):
    counts = {}
    for step, pairs in written.items():
        if pairs is None:
            continue
        for (code, key), record in new.items():
            if (code, key) not in pairs and owns(step, key, record):
                counts[key] = counts.get(key, 0) + 1
    return [f"- {key}: {counts[key]} countries" for key in sorted(counts)]


def _old_facts(countries, today):
    by_country = {}
    for code, key, date in data.stale_facts(countries, today):
        by_country.setdefault(code, []).append(f"{key} {date}")
    return [f"- {code}: {', '.join(found)}" for code, found in sorted(by_country.items())]


def _log_entry(today, steps, changes, errors):
    lines = [f"## {today.isoformat()}", "", f"steps: {', '.join(steps)}"]
    lines.append("changed:" if changes else "changed: none")
    lines.extend(_change_lines(changes))
    lines.append("errors:" if errors else "errors: none")
    lines.extend(f"- {e}" for e in errors)
    return "\n" + "\n".join(lines) + "\n"


def _text(path):
    return path.read_bytes().replace(b"\r\n", b"\n") if path.is_file() else None


def _differing(stage, data_dir):
    """The files of the data folder that the staged copy changed or removed."""
    names = {p.relative_to(folder).as_posix() for folder in (stage, data_dir)
             for p in folder.rglob("*") if p.is_file()}
    return sorted(n for n in names if _text(stage / n) != _text(data_dir / n))


def _put(path, body):
    if body is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    try:
        part.write_bytes(body)
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def _publish(stage, data_dir, names):
    """Copy the named files back. All of them or, when stopped, none."""
    old = {n: (data_dir / n).read_bytes() if (data_dir / n).is_file() else None for n in names}
    try:
        for name in names:
            source = stage / name
            _put(data_dir / name, source.read_bytes() if source.is_file() else None)
    except BaseException:
        for name, body in old.items():
            _put(data_dir / name, body)
        raise


def _section(title, lines):
    print(f"\n{title}")
    print("\n".join(lines) if lines else "none")


def _verdict(written, good):
    """The last line when a run did not refresh everything it was asked to, else None."""
    failed = [name for name, pairs in written.items() if pairs is None]
    if failed and len(failed) == len(written):
        who = f"all {len(failed)} sources" if len(failed) > 1 else failed[0]
        return f"Nothing was refreshed: {who} failed. Check the connection and run again."
    if not good:
        return "Nothing was refreshed: the new data was not kept, see Errors."
    if failed:
        whose = "their" if len(failed) > 1 else "its"
        return f"Not refreshed: {', '.join(failed)} failed, so {whose} old values stay."
    return None


def run(steps, dry_run, today, data_dir):
    data_dir = pathlib.Path(data_dir)
    errors = []
    with tempfile.TemporaryDirectory() as tmp:
        stage = pathlib.Path(tmp) / "data"
        shutil.copytree(data_dir, stage)
        old = _records(common.load_data(data_dir)[0])
        written = {name: _import(name, stage, errors) for name in STEPS if name in steps}
        good = True
        try:
            _keep_later_sources(stage, old, written)
            print("== check-data")
            if _check_data(stage, today):
                errors.append("check-data found problems, the old data stays")
                good = False
        except Exception as error:
            errors.append(f"check-data: {_clean(f'{type(error).__name__}: {error}', stage)}")
            good = False
        kept = stage if good else data_dir
        print("== coverage")
        coverage.main(["--data-dir", str(kept)])
        if good:
            print("== status")
            # A dry run throws the copy away: how many files changed in it says nothing.
            quiet = contextlib.redirect_stdout(io.StringIO()) if dry_run else contextlib.nullcontext()
            try:
                with quiet:
                    status.main(["--data-dir", str(stage)])
            except Exception as error:
                errors.append(f"status: {_clean(f'{type(error).__name__}: {error}', stage)}")
                good = False
                kept = data_dir
        doc = common.load_data(kept)[0]
        new = _records(doc)
        changes = _changes(old, new)

        _section("Changed values", _change_lines(changes))
        # After a run that refreshed nothing, "none" would read as "all was renewed".
        if good and any(pairs is not None for pairs in written.values()):
            title = "Not renewed, the old value stays"
            if None in written.values():
                title = "Not renewed by the sources that worked, the old value stays"
            _section(title, _not_renewed(new, written))
        _section("Older than 18 months", _old_facts(doc["countries"], today))
        _section("Band limits that moved (wtm/constants.py)", bands.moved(doc["countries"]))
        _section("By hand", BY_HAND.splitlines())
        _section("Errors", [f"- {e}" for e in errors])

        if dry_run:
            print("\nDry run: nothing was written.")
        else:
            # After a failure only the log goes back.
            out = stage if good else pathlib.Path(tmp) / "failed"
            if not good:
                out.mkdir()
                with contextlib.suppress(FileNotFoundError):
                    shutil.copy(data_dir / LOG, out / LOG)
            log = out / LOG
            before = log.read_text(encoding="utf-8") if log.is_file() else LOG_HEADER
            data.write_text(log, before + _log_entry(today, list(written), changes, errors))
            _publish(out, data_dir, _differing(stage, data_dir) if good else [LOG])
        verdict = _verdict(written, good)
        if verdict:
            print(f"\n{verdict}")
    return 1 if errors else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.refresh")
    p.add_argument("--only", help=f"some of {','.join(STEPS)}")
    p.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    args = p.parse_args(argv)
    wanted = STEPS if args.only is None else [n.strip() for n in args.only.split(",")]
    unknown = [n for n in wanted if n not in STEPS]
    if unknown:
        print(f"unknown source {', '.join(repr(n) for n in unknown)}. Valid: {', '.join(STEPS)}")
        return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    return run([n for n in STEPS if n in wanted], args.dry_run, datetime.date.today(),
               common.DATA_DIR)


if __name__ == "__main__":
    sys.exit(main())
