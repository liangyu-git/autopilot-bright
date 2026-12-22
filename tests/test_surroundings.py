"""The machine as the user sees it: their Python, their gh, and checks written as people write them."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from helpers import CONVENTIONAL, SCRIPTS, Repo

import doctor
import status


class Machine(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.bin = Path(self.repo.tmp.name) / "bin"
        self.bin.mkdir()
        self.repo.env["PATH"] = "%s:%s" % (self.bin, self.repo.env["PATH"])

    def tearDown(self):
        self.repo.close()

    def tool(self, name, text):
        (self.bin / name).write_text("#!/bin/sh\n" + text)
        (self.bin / name).chmod(0o755)


class PathTest(Machine):
    def in_common(self, code):
        return subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import common, os, shutil; %s"
                               % (str(SCRIPTS), code)], env=self.repo.env, stdout=subprocess.PIPE,
                              universal_newlines=True).stdout.strip()

    def test_child_processes_get_the_path_the_session_had(self):
        self.repo.env.update(AUTOPILOT_PATH="/a:/b", AUTOPILOT_VIRTUAL_ENV="", VIRTUAL_ENV="/uv", UV="/uv/bin/uv")
        self.assertEqual(self.in_common("print(os.environ['PATH'], os.environ.get('VIRTUAL_ENV'), 'AUTOPILOT_PATH' in os.environ)"),
                         "/a:/b None False")
        self.repo.env["AUTOPILOT_VIRTUAL_ENV"] = "/mine"
        self.assertEqual(self.in_common("print(os.environ.get('VIRTUAL_ENV'))"), "/mine")

    @unittest.skipUnless(shutil.which("uv"), "needs uv")
    def test_the_setup_of_a_task_runs_the_users_python(self):
        self.tool("python3", "echo mine\n")
        self.repo.setup_profile(worktree_setup=["python3 --version"], verify=[])
        self.repo.env["HOME"] = os.environ["HOME"]  # uv finds its own Python there
        out = subprocess.run(["sh", str(SCRIPTS / "run"), "task.py", "start", "one"], cwd=str(self.repo.root), env=self.repo.env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(json.loads(out.stdout)["setup"][0]["tail"].strip(), "mine", out.stderr)


class GhTest(Machine):
    def test_status_goes_on_when_github_does_not_answer(self):
        run = subprocess.run
        self.tool("gh", "")
        path, os.environ["PATH"] = os.environ["PATH"], self.repo.env["PATH"]
        try:
            def late(args, **kw):
                raise subprocess.TimeoutExpired(args, kw["timeout"])
            subprocess.run = late
            self.assertIsNone(status.open_prs(self.repo.root))
        finally:
            subprocess.run, os.environ["PATH"] = run, path

    def test_the_accounts_of_an_old_gh_are_seen(self):
        old, new, run = "  Logged in to github.com as ana (oauth_token)", "  Logged in to github.com account bob (keyring)", doctor.run
        try:
            doctor.run = lambda *a, **k: (0, "github.com\n%s\n%s\n  - Active account: true" % (old, new))
            self.assertEqual(doctor.gh_accounts(), ["ana", "bob"])
        finally:
            doctor.run = run


class CheckToolsTest(Machine):
    def missing(self, run):
        self.repo.setup_profile(verify=[{"name": "t", "cwd": ".", "run": run}])
        out = json.loads(self.repo.script("doctor.py", "--json").stdout)
        return [r["detail"].split(" ")[0] for r in out if r["check"] == "verify"]

    def test_a_check_is_read_as_the_shell_reads_it(self):
        self.tool("have", "")
        (self.repo.root / "api").mkdir()
        (self.repo.root / "api/x.sh").write_text("")
        for run in ("have a && have b", "(cd api && have b)", "(cd api && ./x.sh)", 'FOO="a b" have', '"./api/x.sh"', "test -f a",
                    "timeout 60 have", "source .venv/bin/activate && no-such-tool", ". ./env.sh && no-such-tool",
                    "export A=1; have", "if have; then no-such-tool; fi"):
            self.assertEqual(self.missing(run), [], run)

    def test_every_command_of_a_check_is_looked_for(self):
        for run in ("have-not a", "git --version && have-not b", "(cd api && have-not)", 'FOO="a b" have-not'):
            self.assertEqual(self.missing(run), ["have-not"], run)


if __name__ == "__main__":
    unittest.main()
