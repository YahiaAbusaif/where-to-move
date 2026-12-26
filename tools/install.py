"""Copy the skill to a folder that AI assistants read: python3 -m tools.install [--to FOLDER]

The default, ~/.agents/skills, is read by Codex, Antigravity, Gemini CLI and others. Run it again to update: it replaces
the installed folder, changes made there included.
"""

import argparse
import pathlib
import shutil
import sys
import tempfile

NAME = "where-to-move"
SOURCE = pathlib.Path(__file__).resolve().parent.parent / "skills" / NAME


def _check_old(target):
    skill = target / "SKILL.md"
    if not skill.is_file() or f"name: {NAME}" not in skill.read_text(encoding="utf-8").splitlines():
        raise ValueError(f"{target} exists and is not this skill. Nothing was changed.")
    if any(target.rglob("relocation-plan")):
        raise ValueError(f"{target} holds a relocation-plan folder. Move it out first. Nothing was changed.")


def install(skills_dir):
    """Copy first and swap after, so a failed copy leaves the old version in place."""
    skills_dir = pathlib.Path(skills_dir).expanduser()
    target = skills_dir / NAME
    if target.resolve() == SOURCE:
        raise ValueError("That is the skill's own folder in this repo. Nothing was changed.")
    if target.exists():
        _check_old(target)
    skills_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=skills_dir, prefix=".wtm-") as tmp:
        fresh = pathlib.Path(tmp) / "new"
        shutil.copytree(SOURCE, fresh, ignore=shutil.ignore_patterns("__pycache__", "relocation-plan"))
        old = pathlib.Path(tmp) / "old"
        if target.exists():
            target.rename(old)
        try:
            fresh.rename(target)
        except OSError:
            if old.exists():
                old.rename(target)
            raise
    return target


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python3 -m tools.install")
    parser.add_argument("--to", default="~/.agents/skills", help="the folder that holds skills")
    args = parser.parse_args(argv)
    try:
        print(f"Installed in {install(args.to)}. Start a new chat to use it.")
    except (OSError, ValueError) as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
