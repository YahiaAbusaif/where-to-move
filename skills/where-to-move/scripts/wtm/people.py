"""One private folder per person inside relocation-plan/."""

import unicodedata

from . import data

FACTS = """# What this person told us

Private. Stays in this folder. One line per fact: date, the fact, who said it when it was not them.

"""
# Names Windows refuses, and folders a plan makes itself.
RESERVED = {"con", "prn", "aux", "nul", *(f"{d}{n}" for d in ("com", "lpt") for n in range(1, 10)),
            "deep-dives", "what-if"}


def folder_name(name):
    """A folder name made of the letters and digits of the name, in any alphabet."""
    kept = "".join(c if unicodedata.category(c)[0] in "LMN" else " "
                   for c in unicodedata.normalize("NFC", name).casefold())
    result = "-".join(kept.split())[:60]
    if not result or result in RESERVED:
        raise ValueError(f"{name!r} cannot be a folder name. Use a first name or a nickname.")
    return result


def _hide_from_git(root):
    path = root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if text.split()[-1:] != ["*"]:  # last, so no line after it brings a file back
        data.write_text(path, f"{text.rstrip()}\n*\n".lstrip())


def open_person(root, name):
    """The person's folder, made when it is missing, and whether it is new."""
    folder = root / folder_name(name)
    new = not folder.exists()
    root.mkdir(parents=True, exist_ok=True)
    folder.mkdir(mode=0o700, exist_ok=True)
    _hide_from_git(root)
    if not (folder / "facts.md").exists():
        data.write_text(folder / "facts.md", FACTS)
    return folder, new


def list_people(root):
    if not root.is_dir():
        return []
    _hide_from_git(root)
    return sorted(p.name for p in root.iterdir()
                  if p.is_dir() and p.name not in RESERVED and not p.name.startswith("."))


def has_old_plan(root):
    """Version 0.3 kept one plan directly in relocation-plan/."""
    return any((root / name).exists() for name in ("answers.json", "STATUS.md"))
