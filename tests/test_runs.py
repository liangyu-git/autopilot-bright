"""A run is found, taken up, started and finished without a person helping."""

import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import CONVENTIONAL, ROOT, Repo  # noqa: E402


class RunTestCase(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile(commit_artifacts=True)

    def tearDown(self):
        self.repo.close()

    def t(self, *args, **kwargs):
        return self.repo.script("tickets.py", *args, **kwargs).stdout.strip()

    def start(self, *args):
        return json.loads(self.repo.script("task.py", "start", *args).stdout)

    def refused(self, name, *args, **kwargs):
        p = self.repo.script(name, *args, check=False, **kwargs)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        return p.stderr

    def run_on(self, slug, *args):
        """A task with its run, one commit and a push, the way the skills start one."""
        started = self.start(slug, *args)
        path = Path(started["path"])
        self.t("new", "--slug", slug, "--mode", "quick", "--request", "x", "--branch", started["branch"], cwd=path)
        (path / (slug + ".txt")).write_text(slug)
        self.repo.git("add", "-A", cwd=path)
        self.repo.git("commit", "-q", "-m", "feat: " + slug, cwd=path)
        self.repo.git("push", "-q", "origin", "HEAD:" + started["branch"], cwd=path)
        return path, started["branch"]

    def merge(self, branch, how):
        """Merge a pushed branch on the remote the way GitHub's three buttons do."""
        git = self.repo.git
        git("fetch", "-q", "origin")
        git("reset", "-q", "--hard", "origin/main")
        git("commit", "-q", "--allow-empty", "-m", "chore: meanwhile")
        if how == "merge":
            git("merge", "-q", "--no-ff", "-m", "Merge", "origin/" + branch)
        elif how == "squash":
            git("merge", "-q", "--squash", "origin/" + branch)
            git("commit", "-q", "-m", "feat: squashed")
        else:
            git("cherry-pick", "origin/main..origin/" + branch)
        git("push", "-q", "origin", "main")
        git("push", "-q", "origin", ":" + branch)


class WhichRunTest(RunTestCase):
    def test_the_run_of_the_branch_is_meant_however_many_were_merged(self):
        for slug in ("one", "two"):
            path, branch = self.run_on(slug)
            self.repo.script("task.py", "finish", slug)
            self.merge(branch, "rebase")
        path = Path(self.start("three")["path"])
        self.assertIn("name the run with --run", self.refused("tickets.py", "show", cwd=path))
        self.t("new", "--slug", "three", "--mode", "quick", "--request", "x", cwd=path)
        self.assertEqual(json.loads(self.t("show", cwd=path))["slug"], "three")
        self.t("stage", "build", "--next", "x", cwd=path)
        tasks = json.loads(self.repo.script("status.py", "--json").stdout)["tasks"]
        self.assertEqual([[r["slug"] for r in t["runs"]] for t in tasks], [["three"]])
        self.assertEqual([t["slug"] for t in json.loads(self.repo.script("task.py", "list").stdout)], ["three"])

    def test_of_two_runs_on_one_branch_the_open_one_is_meant(self):
        self.t("new", "--slug", "b", "--mode", "quick", "--request", "x")
        self.t("stage", "done")
        self.t("new", "--slug", "a", "--mode", "quick", "--request", "x")
        self.assertEqual(json.loads(self.t("show"))["slug"], "a")
        self.t("stage", "done")
        self.assertEqual(json.loads(self.t("show"))["slug"], "a")


class WhichSessionTest(RunTestCase):
    def marker(self, slug="login"):
        return json.loads((self.repo.root / ".git/autopilot/active" / (slug + ".json")).read_text())

    def flights(self):
        return sorted(f.stem for f in (self.repo.root / ".git/autopilot/flights").glob("*.json"))

    def hook(self, name, session):
        event = {"session_id": session, "cwd": str(self.repo.root)}
        return self.repo.script("hooks.py", name, stdin=json.dumps(event)).stdout.strip()

    def test_a_run_follows_the_session_that_works_on_it(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        path = Path(self.start("login")["path"])
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "x", cwd=path)
        works = [lambda: self.start("login"),
                 lambda: self.t("stage", "build", "--next", "x", cwd=path),
                 lambda: self.t("decide", "--by", "pm", "--text", "x", cwd=path),
                 lambda: self.t("add", "epic", "--title", "x", cwd=path),
                 lambda: self.t("mark", "E01", "ready", cwd=path)]
        for n, work in enumerate(works, 2):
            session = "s-%d" % n
            self.repo.env["CLAUDE_CODE_SESSION_ID"] = session
            self.t("show", cwd=path)
            self.assertEqual(self.marker()["session"], "s-%d" % (n - 1), "looking takes nothing over")
            work()
            self.assertEqual(self.marker()["session"], session)
            self.assertEqual(self.flights(), [session], "the strip moves with the run")
            self.assertIn("block", self.hook("stop", session))
            self.assertEqual(self.hook("stop", "s-%d" % (n - 1)), "")

    def test_a_strip_that_already_flies_keeps_its_own_flight(self):
        for session, slug in (("s-1", "one"), ("s-2", "two")):
            self.repo.env["CLAUDE_CODE_SESSION_ID"] = session
            self.t("new", "--slug", slug, "--mode", "quick", "--request", "x")
        self.t("stage", "--run", "one", "build", "--next", "x")
        self.assertEqual(self.flights(), ["s-2"])
        flight = json.loads((self.repo.root / ".git/autopilot/flights/s-2.json").read_text())
        self.assertEqual(sorted(flight["runs"]), ["one", "two"])

    def test_a_resumed_session_is_told_where_its_run_is(self):
        entry, = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["SessionStart"]
        self.assertEqual(entry["matcher"].split("|"), ["compact", "resume"])
        name = entry["hooks"][0]["command"].split()[-1]
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "x")
        self.assertIn("autopilot run `login`", self.hook(name, "s-1"))
        self.assertEqual(self.hook(name, "s-2"), "")


class SlugTest(RunTestCase):
    def test_any_bug_id_gives_one_slug_and_a_branch_that_keeps_the_id(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        for ident, slug, branch in (("EBUG-12", "fix-ebug-12", "dev/ana/autopilot-fix-EBUG-12"),
                                    ("BUG: 7", "fix-bug-7", "dev/ana/autopilot-fix-BUG-7")):
            given = "fix-" + ident
            self.t("route", "--stop", given + "=Total", "--stop", "fix-1=Crash")
            started = self.start(given, "--kind", "fix", "--id", ident)
            path = Path(started["path"])
            self.assertEqual((path.name, started["branch"]), (slug, branch))
            run = self.t("new", "--slug", given, "--mode", "fix", "--request", "x", "--branch", branch, cwd=path)
            self.assertEqual(Path(run).name, slug)
            self.t("stage", "--run", given, "fix", "--next", "x", cwd=path)
            view = json.loads((self.repo.root / ".git/autopilot/flights/s-1.json").read_text())["view"]
            self.assertEqual([s["state"] for s in view["stops"]], ["now", "ahead"])
            self.assertEqual(self.repo.script("task.py", "path", given).stdout.strip(), str(path))
            self.repo.script("task.py", "finish", given, "--force")
            self.assertFalse(path.exists())

    def test_a_slug_of_nothing_is_refused(self):
        self.assertIn("slug", self.refused("task.py", "start", "登入"))


if __name__ == "__main__":
    unittest.main()
