"""Sends a contribution as a pull request with the GitHub command line `gh`. Nothing is cloned, and a second try goes on
where the first one stopped."""

import base64
import hashlib
import json
import os
import re
import subprocess
import time

from .contribute import content_id, title

TRIES, PAUSE, LIMIT = 10, 2, 60
LOGIN_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9_])?")
FORK_RE = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9._-]+")
BODY = """Public facts about countries or scholarships, read on the linked pages while the skill worked on a plan. One new \
file, made by `wtm.py contribute` and shown to the sender before it was sent.

The sender agrees that these facts are published under the MIT licence of this repo."""


class SendError(Exception):
    """It was not sent. The message says why, what is already on GitHub, and the other way."""


class _Refused(Exception):
    """GitHub, or `gh`, said no to one call."""


def file_text(content):
    return json.dumps(content, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


class _Gh:
    def __init__(self, run):
        self.run = run

    def _call(self, args, body=None):
        done = self.run(["gh", *args], input=None if body is None else json.dumps(body), capture_output=True, text=True,
                        encoding="utf-8", timeout=LIMIT, env=dict(os.environ, GH_PROMPT_DISABLED="1", NO_COLOR="1"))
        if done.returncode:
            raise _Refused((done.stderr or done.stdout or "no reason given").strip()[:300])
        return done.stdout

    def signed_in(self):
        try:
            self._call(["auth", "status", "--hostname", "github.com"])
        except (OSError, _Refused):
            return False
        return True

    def api(self, method, path, body=None):
        args = ["api", "--hostname", "github.com", "--method", method, path]
        return json.loads(self._call(args if body is None else [*args, "--input", "-"], body))


def _only_the_file(files, content):
    """Whether a list of changed files is the one new file that was shown, byte for byte."""
    text = file_text(content).encode("utf-8")
    sha = hashlib.sha1(b"blob %d\0" % len(text) + text, usedforsecurity=False).hexdigest()  # how git names a content
    want = (f"contributions/{content_id(content)}.json", "added", sha)
    return [(f["filename"], f["status"], f["sha"]) for f in files] == [want]


def _existing(gh, repo, listing, content):
    """The address of the pull request that is there already, or None. It must hold what was shown and nothing else."""
    found = gh.api("GET", listing)
    if not found:
        return None
    link = found[0]["html_url"]
    if not _only_the_file(gh.api("GET", f"repos/{repo}/pulls/{int(found[0]['number'])}/files"), content):
        raise _Refused(f"{link} has the same branch, but something else is in it")
    return link


def _check_branch(gh, repo, head, content, wait):
    """The branch adds the file that was shown and nothing else, also when it was there before."""
    for left in reversed(range(TRIES)):
        found = gh.api("GET", f"repos/{repo}/compare/main...{head}")
        if found["total_commits"]:
            break
        if not left:
            raise _Refused("the branch adds nothing, the same file may be in the repo already")
        wait(PAUSE)
    if found["total_commits"] != 1 or not _only_the_file(found["files"], content):
        raise _Refused(f"the branch {head} has something else in it, so no pull request was opened")


def _wait_for(gh, fork, wait):
    """A new fork is filled in the background."""
    for left in reversed(range(TRIES)):
        try:
            return gh.api("GET", f"repos/{fork}/git/ref/heads/main")
        except _Refused:
            if not left:
                raise _Refused(f"the fork {fork} has no branch main yet") from None
            wait(PAUSE)


def _make_branch(gh, home, branch, sha):
    try:
        gh.api("POST", f"repos/{home}/git/refs", {"ref": f"refs/heads/{branch}", "sha": sha})
    except _Refused as e:
        if "already exists" not in str(e):
            raise


def _put_file(gh, home, branch, content, who):
    text, path = file_text(content), f"repos/{home}/contents/contributions/{content_id(content)}.json"
    try:
        gh.api("PUT", path, {"message": title(content), "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
                             "branch": branch, "author": who, "committer": who})
    except _Refused as refused:
        try:
            there = gh.api("GET", f"{path}?ref={branch}")
        except _Refused:
            raise refused from None
        if base64.b64decode(there["content"]).decode("utf-8") != text:
            raise _Refused(f"the branch {branch} of {home} has another file with this name") from None


def _open(gh, repo, listing, content, head):
    try:
        return gh.api("POST", f"repos/{repo}/pulls", {"title": title(content), "head": head, "base": "main", "body": BODY})["html_url"]
    except _Refused:
        link = _existing(gh, repo, listing, content)
        if link is None:
            raise
        return link


def _steps(gh, content, repo, wait, done):
    """The address of the pull request. `done` collects what is on GitHub by now."""
    user = gh.api("GET", "user")
    login = user["login"]
    if not LOGIN_RE.fullmatch(login):
        raise ValueError("login")
    who = {"name": login, "email": f"{int(user['id'])}+{login}@users.noreply.github.com"}
    branch = f"contribution-{content_id(content)}"
    listing = f"repos/{repo}/pulls?state=all&head={login}:{branch}"
    link = _existing(gh, repo, listing, content)
    if link is not None:
        return link
    own = login.lower() == repo.split("/")[0].lower()
    home = repo if own else gh.api("POST", f"repos/{repo}/forks", {"default_branch_only": True})["full_name"]
    if not FORK_RE.fullmatch(home):
        raise ValueError("fork")
    if not own:
        done.append(f"the fork {home}")
    # The branch starts from the main repo, so nothing somebody changed in their fork comes along.
    sha = gh.api("GET", f"repos/{repo}/git/ref/heads/main")["object"]["sha"]
    if not own:
        _wait_for(gh, home, wait)
    _make_branch(gh, home, branch, sha)
    done.append(f"the branch {branch} in {home}")
    _put_file(gh, home, branch, content, who)
    _check_branch(gh, repo, f"{login}:{branch}", content, wait)
    return _open(gh, repo, listing, content, f"{login}:{branch}")


def send(content, repo, run=None, wait=None):
    """The address of the pull request with this content, a new one or the one that is there already."""
    gh, done, number = _Gh(run or subprocess.run), [], content_id(content)
    other = f"The other way is a ready issue: --issue {number}"
    try:
        if not gh.signed_in():
            raise SendError(f"`gh` is not installed or not signed in (`gh auth login`). {other}")
        link = _steps(gh, content, repo, wait or time.sleep, done)
        if not str(link).startswith("https://github.com/"):
            raise ValueError("link")
        return link
    except _Refused as e:
        why = str(e)
    except subprocess.TimeoutExpired:
        why = "GitHub did not answer in time"
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        why = "GitHub gave an answer that does not fit"
    there = f"On GitHub by now: {', '.join(done)}. Running it again goes on from there." if done else "Nothing is on GitHub."
    raise SendError(f"The pull request was not made: {why}. {there} {other}")
