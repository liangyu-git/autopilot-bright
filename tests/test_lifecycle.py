"""What happens to a run between its start and its end: other machines, other sessions, cut off half-way."""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ROOT, SCRIPTS  # noqa: E402
from test_runs import RunTestCase  # noqa: E402


class LifeTestCase(RunTestCase):
    def setUp(self):
        super().setUp()
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.state = self.repo.root / ".git/autopilot"

    def marker(self, slug="login"):
        return json.loads((self.state / "active" / (slug + ".json")).read_text())

    def hook(self, name="stop", session="s-1", **extra):
        event = dict({"session_id": session, "cwd": str(self.repo.root)}, **extra)
        return self.repo.script("hooks.py", name, stdin=json.dumps(event)).stdout.strip()

    def new(self, slug="login", mode="quick", *start):
        started = self.start(slug, *start)
        path = Path(started["path"])
        self.t("new", "--slug", slug, "--mode", mode, "--request", "x", "--branch", started["branch"], cwd=path)
        return path, started["branch"]

    def push(self, path, branch):
        self.repo.git("push", "-q", "origin", "HEAD:" + branch, cwd=path)

    def set(self, *changes):
        args = [x for c in changes for x in ("--set", c)]
        self.repo.script("config.py", "write", "--from", "profile", *args)

    def mate(self, branch, name="mate.txt"):
        """A commit pushed to the branch from another machine."""
        there = Path(self.repo.tmp.name) / "mate"
        if not there.exists():
            self.repo.git("clone", "-q", str(self.repo.origin), str(there))
        self.repo.git("fetch", "-q", "origin", cwd=there)
        self.repo.git("checkout", "-q", "-B", branch, "origin/" + branch, cwd=there)
        self.grow(there, name)
        self.repo.git("push", "-q", "origin", branch, cwd=there)


OLD_GIT = """#!/bin/sh
if [ "$1" = rev-parse ] && [ "$2" = --path-format=absolute ]; then
  echo "$2"; shift 2; exec "%s" rev-parse "$@"
fi
exec "%s" "$@"
"""


class OldGitTest(LifeTestCase):
    def test_git_without_absolute_paths_puts_nothing_in_the_project(self):
        folder = Path(self.repo.tmp.name) / "bin"
        folder.mkdir()
        real = shutil.which("git")
        (folder / "git").write_text(OLD_GIT % (real, real))
        (folder / "git").chmod(0o755)
        self.repo.env["PATH"] = "%s%s%s" % (folder, os.pathsep, self.repo.env["PATH"])
        path, _ = self.new()
        deep = path / "deep"
        deep.mkdir()
        self.t("stage", "build", "--next", "x", cwd=deep)
        self.assertIn("block", self.hook(cwd=str(deep)))
        self.assertEqual(self.repo.git("status", "--porcelain", "-uall"), "")
        self.assertNotIn("path-format", self.repo.git("status", "--porcelain", "-uall", cwd=path))

    def test_nobody_asks_for_absolute_paths(self):
        for f in [*SCRIPTS.glob("*.py"), ROOT / "hooks/flight/register.tsx"]:
            self.assertNotIn("--path-format", f.read_text(encoding="utf-8"), f.name)


if __name__ == "__main__":
    unittest.main()
