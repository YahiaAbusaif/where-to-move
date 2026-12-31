"""Sending a contribution with `gh`. A fake answers every call, nothing here reaches GitHub."""

import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from tests import helpers
from wtm import pull_request
from wtm.contribute import content_id, title
from wtm.pull_request import SendError, send

CONTENT = {"format": 1, "countries": {"AA": {"facts": {"pr_years": {
    "value": 4, "date": "2026-12", "source": "Law, https://example.gov/law", "tier": "A"}}}}, "study": {}, "scholarships": []}
ID = content_id(CONTENT)
BRANCH = f"contribution-{ID}"
PR = "https://github.com/up/skill/pull/7"
TEXT = pull_request.file_text(CONTENT).encode("utf-8")
FILE = {"filename": f"contributions/{ID}.json", "status": "added", "sha": hashlib.sha1(b"blob %d\0" % len(TEXT) + TEXT).hexdigest()}
OTHER = {"filename": "README.md", "status": "modified", "sha": "1" * 40}
OPEN = [{"html_url": PR, "number": 7}]


class FakeGh:
    """Answers by method and address. An answer is JSON, or a text for a failure, or a list used one call at a time."""

    def __init__(self, login="mia", **answers):
        self.calls, self.login = [], login
        self.answers = {
            "auth": {}, "GET user": {"login": login, "id": 42}, "GET pulls": [],
            "POST forks": {"full_name": f"{login}/skill"}, "GET main": {"object": {"sha": "abc"}},
            "GET fork main": {"object": {"sha": "old"}}, "POST refs": {}, "PUT file": {}, "GET file": "HTTP 404",
            "POST pulls": {"html_url": PR}, "GET compare": {"total_commits": 1, "files": [FILE]}, "GET files": [FILE]}
        self.queues = {k: list(v) for k, v in answers.items() if isinstance(v, tuple)}
        self.answers.update({k: v for k, v in answers.items() if not isinstance(v, tuple)})

    def name(self, args):
        if args[1] == "auth":
            return "auth"
        method = args[args.index("--method") + 1]
        path = next(a for a in args[2:] if a == "user" or a.startswith("repos/")).split("?")[0]
        if path == "user":
            return f"{method} user"
        if path.endswith("git/ref/heads/main"):
            return f"{method} main" if path.startswith("repos/up/") else f"{method} fork main"
        if "/compare/" in path:
            return f"{method} compare"
        last = "file" if "/contents/" in path else path.rsplit("/", 1)[-1]
        return f"{method} {last}"

    def __call__(self, args, **kw):
        name = self.name(args)
        body = json.loads(kw["input"]) if kw.get("input") else None
        self.calls.append((name, args, body, kw))
        answer = self.queues[name].pop(0) if name in self.queues else self.answers[name]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, str):
            return subprocess.CompletedProcess(args, 1, "", answer)
        return subprocess.CompletedProcess(args, 0, json.dumps(answer), "")

    def names(self):
        return [c[0] for c in self.calls]

    def body(self, name):
        return next(c[2] for c in self.calls if c[0] == name)

    def args(self, name):
        return next(c[1] for c in self.calls if c[0] == name)


class SendTest(unittest.TestCase):
    def send(self, gh, repo="up/skill"):
        self.waits = []
        return send(CONTENT, repo, run=gh, wait=self.waits.append)

    def fails(self, gh):
        with self.assertRaises(SendError) as caught:
            self.send(gh)
        self.assertIn("--issue", str(caught.exception))
        return str(caught.exception)

    def test_the_whole_way(self):
        gh = FakeGh()
        self.assertEqual(self.send(gh), PR)
        self.assertEqual(gh.names(), ["auth", "GET user", "GET pulls", "POST forks", "GET main", "GET fork main",
                                      "POST refs", "PUT file", "GET compare", "POST pulls"])
        self.assertIn(f"head=mia:{BRANCH}", " ".join(gh.args("GET pulls")))
        self.assertEqual(gh.body("POST refs"), {"ref": f"refs/heads/{BRANCH}", "sha": "abc"})
        self.assertIn("repos/mia/skill/git/refs", gh.args("POST refs"))
        self.assertIn(f"repos/mia/skill/contents/contributions/{ID}.json", gh.args("PUT file"))
        self.assertEqual(json.loads(base64.b64decode(gh.body("PUT file")["content"])), CONTENT)
        self.assertEqual(gh.body("PUT file")["branch"], BRANCH)
        pull = gh.body("POST pulls")
        self.assertEqual((pull["title"], pull["head"], pull["base"]), (title(CONTENT), f"mia:{BRANCH}", "main"))
        self.assertIn("MIT", pull["body"])

    def test_the_commit_shows_no_address(self):
        gh = FakeGh()
        self.send(gh)
        who = {"name": "mia", "email": "42+mia@users.noreply.github.com"}
        commit = gh.body("PUT file")
        self.assertEqual((commit["author"], commit["committer"], commit["message"]), (who, who, title(CONTENT)))

    def test_the_owner_needs_no_fork(self):
        gh = FakeGh("Up")
        self.assertEqual(self.send(gh), PR)
        self.assertNotIn("POST forks", gh.names())
        self.assertNotIn("GET fork main", gh.names())
        self.assertIn("repos/up/skill/git/refs", gh.args("POST refs"))

    def test_an_existing_pull_request_is_named_and_nothing_is_sent(self):
        gh = FakeGh(**{"GET pulls": OPEN})
        self.assertEqual(self.send(gh), PR)
        self.assertEqual(gh.names(), ["auth", "GET user", "GET pulls", "GET files"])
        self.assertIn("repos/up/skill/pulls/7/files", gh.args("GET files"))

    def test_a_pull_request_with_something_else_in_it_is_not_theirs(self):
        for files in ([FILE, OTHER], [OTHER], [], [dict(FILE, sha="2" * 40)], [dict(FILE, status="modified")]):
            for gh in (FakeGh(**{"GET pulls": OPEN, "GET files": files}),
                       FakeGh(**{"GET pulls": ([], OPEN), "POST pulls": "HTTP 422", "GET files": files})):
                self.assertIn(PR, self.fails(gh))

    def test_a_branch_with_more_than_the_file_is_not_opened(self):
        for found in ({"total_commits": 2, "files": [FILE, OTHER]}, {"total_commits": 2, "files": [FILE]},
                      {"total_commits": 1, "files": [dict(FILE, sha="2" * 40)]}, {}):
            with self.subTest(found=found):
                gh = FakeGh(**{"POST refs": "HTTP 422: Reference already exists", "GET compare": found})
                self.fails(gh)
                self.assertNotIn("POST pulls", gh.names())
        self.assertIn(f"repos/up/skill/compare/main...mia:{BRANCH}", gh.args("GET compare"))

    def test_a_commit_that_is_not_seen_yet_is_waited_for(self):
        late = {"total_commits": 0, "files": []}
        gh = FakeGh(**{"GET compare": (late, {"total_commits": 1, "files": [FILE]})})
        self.assertEqual(self.send(gh), PR)
        self.assertEqual(self.waits, [2])
        self.assertIn("already", self.fails(FakeGh(**{"GET compare": late})))

    def test_a_second_try_goes_on_after_a_failure(self):
        same = {"content": base64.encodebytes(pull_request.file_text(CONTENT).encode()).decode()}
        gh = FakeGh(**{"POST refs": "HTTP 422: Reference already exists", "PUT file": "HTTP 422: \"sha\" wasn't supplied",
                       "GET file": same})
        self.assertEqual(self.send(gh), PR)

    def test_a_branch_with_another_file_is_not_used(self):
        other = {"content": base64.b64encode(b"{}").decode()}
        gh = FakeGh(**{"POST refs": "HTTP 422: Reference already exists", "PUT file": "HTTP 422", "GET file": other})
        self.fails(gh)
        self.assertNotIn("POST pulls", gh.names())

    def test_a_pull_request_made_meanwhile_is_named(self):
        gh = FakeGh(**{"GET pulls": ([], OPEN), "POST pulls": "HTTP 422: A pull request already exists"})
        self.assertEqual(self.send(gh), PR)

    def test_a_new_fork_is_waited_for(self):
        gh = FakeGh(**{"GET fork main": ("HTTP 404", "HTTP 409", {"object": {"sha": "old"}})})
        self.assertEqual(self.send(gh), PR)
        self.assertEqual(self.waits, [2, 2])
        gh = FakeGh(**{"GET fork main": "HTTP 404"})
        self.assertIn("mia/skill", self.fails(gh))
        self.assertEqual(gh.names().count("GET fork main"), 10)
        self.assertNotIn("POST refs", gh.names())

    def test_a_refused_step_says_what_is_already_there(self):
        first = self.fails(FakeGh(**{"POST forks": "HTTP 403: Forbidden"}))
        self.assertIn("HTTP 403", first)
        self.assertIn("Nothing is on GitHub", first)
        branch = self.fails(FakeGh(**{"POST refs": "HTTP 422: Object does not exist"}))
        self.assertIn("fork mia/skill", branch)
        last = self.fails(FakeGh(**{"POST pulls": "HTTP 500"}))
        self.assertIn(BRANCH, last)
        self.assertIn("again", last)

    def test_gh_missing_or_signed_out(self):
        for answer in (FileNotFoundError(), "not logged in"):
            message = self.fails(FakeGh(auth=answer))
            self.assertIn("gh auth login", message)

    def test_odd_answers_are_a_send_error(self):
        for name, answer in (("GET user", {}), ("GET user", []), ("GET pulls", {"a": 1}), ("GET main", {"object": None}),
                             ("POST pulls", {}), ("POST forks", {"full_name": "a b;c"}), ("GET user", {"login": "a/../b", "id": 1}),
                             ("POST refs", subprocess.TimeoutExpired("gh", 60))):
            with self.subTest(name=name, answer=answer):
                self.fails(FakeGh(**{name: answer}))

    def test_no_call_uses_a_shell(self):
        gh = FakeGh()
        self.send(gh)
        for name, args, _body, kw in gh.calls:
            self.assertIsInstance(args, list)
            self.assertFalse(kw.get("shell"))
            self.assertEqual(kw["encoding"], "utf-8")
            if name != "auth":
                self.assertEqual(args[:4], ["gh", "api", "--hostname", "github.com"])


def load_command():
    spec = importlib.util.spec_from_file_location("wtm_command", helpers.SCRIPTS / "wtm.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CommandTest(unittest.TestCase):
    """`contribute --pull-request` in this process, so that no real `gh` can be started."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.person = pathlib.Path(self.tmp.name) / "Mona"
        self.person.mkdir()
        self.command = load_command()
        (self.person / "answers.json").write_text(json.dumps({"budget_usd": 1835, "monthly_income_usd": 3725}), encoding="utf-8")
        (self.person / "country-facts.json").write_text(json.dumps({"countries": CONTENT["countries"]}), encoding="utf-8")
        self.run_command()

    def run_command(self, *args, gh=None):
        out = io.StringIO()
        with mock.patch.object(pull_request.subprocess, "run", gh or FakeGh(auth=FileNotFoundError())), \
                mock.patch.object(pull_request.time, "sleep"), contextlib.redirect_stdout(out):
            code = self.command.main(["--data-dir", str(helpers.FIXTURES), "--today", "2026-12-21", "contribute",
                                      str(self.person), *args])
        return code, out.getvalue()

    def test_a_success_is_kept_and_not_offered_again(self):
        gh = FakeGh()
        code, out = self.run_command("--pull-request", ID, "--repo", "up/skill", gh=gh)
        self.assertEqual(code, 0, out)
        self.assertIn(PR, out)
        sent = json.loads((self.person / "contributed.json").read_text(encoding="utf-8"))
        self.assertEqual([(s["id"], s["how"], s["link"]) for s in sent], [(ID, "pull request", PR)])
        self.assertIn("Nothing to send", self.run_command()[1])
        for private in ("Mona", "1835", "3725"):
            self.assertNotIn(private.lower(), json.dumps([c[:3] for c in gh.calls]).lower())

    def test_a_failure_is_said_and_not_kept(self):
        code, out = self.run_command("--pull-request", ID, "--repo", "up/skill", gh=FakeGh(**{"POST forks": "HTTP 403"}))
        self.assertEqual(code, 1)
        self.assertIn(f"--issue {ID}", out)
        self.assertFalse((self.person / "contributed.json").exists())

    def test_another_id_reaches_no_gh(self):
        gh = FakeGh()
        self.assertEqual(self.run_command("--pull-request", "0" * 12, gh=gh)[0], 1)
        self.assertEqual(gh.calls, [])


if __name__ == "__main__":
    unittest.main()
