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


if __name__ == "__main__":
    unittest.main()
