import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = REPO / "tests" / "fixtures"
SCRIPTS = REPO / "skills" / "where-to-move" / "scripts"
SKILL_DIR = REPO / "skills" / "where-to-move"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
