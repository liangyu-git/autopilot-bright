"""checks.py against a GitHub that answers from a list, one answer per look, on a clock that only it moves."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import CONVENTIONAL, Repo  # noqa: E402

import checks  # noqa: E402

HEAD = "a" * 40


class Clock:
    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def run(name="test", status="COMPLETED", conclusion="SUCCESS", number=1, started="2026-12-22T05:05:22Z", workflow="ci"):
    return {"__typename": "CheckRun", "name": name, "workflowName": workflow, "status": status, "conclusion": conclusion,
            "startedAt": started, "detailsUrl": "https://github.com/o/r/actions/runs/%d/job/1" % number}


def status(state, context="jenkins"):
    return {"__typename": "StatusContext", "context": context, "state": state, "targetUrl": "https://ci/1"}


PENDING = run(status="IN_PROGRESS", conclusion="")


class ChecksTest(unittest.TestCase):
    def wait(self, *answers, minutes=None, limit=90, workflows=None):
        """Exit code and output with the script's own times: a look every 15 seconds. An answer is a list of
        checks, a dict for the whole reply, or None for an error; the last one stays."""
        clock, self.looks, self.settled = Clock(), 0, []

        def gh(args, **_):
            answer = answers[min(self.looks, len(answers) - 1)]
            self.looks += 1
            if answer is None:
                return subprocess.CompletedProcess(args, 1, "", "error connecting to api.github.com")
            reply = answer if isinstance(answer, dict) else {"headRefOid": HEAD, "statusCheckRollup": answer}
            return subprocess.CompletedProcess(args, 0, json.dumps(reply), "")
        out = io.StringIO()
        argv = ["checks.py", "12"] + (["--minutes", str(minutes)] if minutes else [])
        with mock.patch.object(checks, "time", clock), mock.patch.object(checks.subprocess, "run", gh), \
                mock.patch.object(checks, "git", lambda *a: HEAD), mock.patch.object(checks, "repo_root", lambda: "."), \
                mock.patch.object(checks, "expected", lambda root: workflows), \
                mock.patch.object(checks.flight, "settle", self.settled.append), mock.patch.object(sys, "argv", argv), \
                mock.patch.object(checks, "load_profile", lambda required: {"ci": {"timeout_minutes": limit}}), \
                contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as end:
            checks.main()
        self.minutes = (clock.now - 1000) / 60
        return end.exception.code, out.getvalue()

    def test_it_waits_for_the_first_check_and_then_for_all(self):
        code, text = self.wait([], [], [PENDING, status("PENDING")], [run(), status("PENDING")],
                               [run(), status("SUCCESS"), run("docs", conclusion="SKIPPED", number=2)])
        self.assertEqual(code, 0, text)
        self.assertIn("3 checks passed", text)
        self.assertGreater(self.minutes, 3)

    def test_checks_that_pass_at_once_are_not_the_whole_ci(self):
        # The gap to the real CI, as seen in real repositories: 114 seconds.
        code, text = self.wait(*([[run("label")]] * 8 + [[run("label"), run(conclusion="FAILURE", number=2)]]))
        self.assertEqual(code, 1, text)
        slow = [[run("label", status="QUEUED", conclusion="")]] * 20
        code, text = self.wait(*(slow + [[run("label")]] * 8 + [[run("label"), run(conclusion="FAILURE", number=2)]]))
        self.assertEqual(code, 1, text)

    def test_once_every_workflow_has_reported_a_short_look_is_enough(self):
        code, text = self.wait([PENDING], [PENDING], [run()], workflows={"ci"})
        self.assertEqual(code, 0, text)
        self.assertLess(self.minutes, 1.6)
        self.assertEqual(self.settled, [True], "the strip says that it only makes sure")
        self.assertEqual(self.wait([PENDING], [run()], workflows={"ci", "e2e"})[0], 0)
        self.assertGreaterEqual(self.minutes, 3, "one of them has not reported")
        # A job that needs the first one appears only when that is through.
        code, text = self.wait([run()], [run(), run("deploy", status="QUEUED", conclusion="", number=2)],
                               [run(), run("deploy", conclusion="FAILURE", number=2)], workflows={"ci"})
        self.assertEqual((code, self.settled), (1, [True, False]), text)

    def test_the_workflows_that_will_report_are_read_from_their_files(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / ".github/workflows"
            self.assertIsNone(checks.expected(root))
            folder.mkdir(parents=True)
            (folder / "a.yml").write_text("name: 'The CI'  # x\non:\n  pull_request:\n")
            (folder / "b.yaml").write_text("on: [push, pull_request]\n")
            (folder / "c.yml").write_text("name: nightly\non:\n  schedule: []\n")
            self.assertEqual(checks.expected(root), {"The CI", ".github/workflows/b.yaml"})
            (folder / "d.yml").write_text("on:\n  workflow_run:\n    workflows: [The CI]\n")
            self.assertIsNone(checks.expected(root))

    def test_a_second_workflow_that_starts_late_still_counts(self):
        code, text = self.wait([run()], [run(), run("e2e", status="QUEUED", conclusion="", number=2)],
                               [run(), run("e2e", conclusion="FAILURE", number=2)])
        self.assertEqual(code, 1, text)

    def test_the_first_failure_ends_it_with_name_and_link(self):
        code, text = self.wait([PENDING, run("lint", conclusion="FAILURE", number=7)])
        self.assertEqual((code, self.looks), (1, 1))
        self.assertIn("ci / lint: failure https://github.com/o/r/actions/runs/7/job/1", text)
        self.assertEqual(self.wait([status("ERROR")])[0], 1)

    def test_a_check_that_was_run_again_counts_once(self):
        code, text = self.wait([run(conclusion="FAILURE"), run(started="2026-12-22T06:00:00Z")])
        self.assertEqual(code, 0, text)

    def test_a_run_replaced_by_a_newer_one_does_not_count(self):
        newer = run(number=2, started="2026-12-22T06:00:00Z")
        code, text = self.wait([run(conclusion="CANCELLED"), dict(newer, status="QUEUED", conclusion="")],
                               [run(conclusion="CANCELLED"), newer])
        self.assertEqual(code, 0, text)
        # Cancelled a moment before the run that replaces it is there.
        self.assertEqual(self.wait([run(conclusion="CANCELLED")], [run(conclusion="CANCELLED"), newer])[0], 0)
        code, text = self.wait([run(conclusion="CANCELLED")])
        self.assertEqual(code, 1, text)
        self.assertIn("cancelled", text)

    def test_two_workflows_with_a_check_of_the_same_name_both_count(self):
        for other in (run(conclusion="FAILURE", workflow="nightly"), run(conclusion="FAILURE", number=2)):
            code, text = self.wait([other, run(number=3, started="2026-12-22T06:00:00Z")])
            self.assertEqual(code, 1, text)

    def test_a_merge_conflict_is_said(self):
        for found in ([], [run()]):
            conflict = {"headRefOid": HEAD, "statusCheckRollup": found, "mergeable": "CONFLICTING", "mergeStateStatus": "DIRTY"}
            code, text = self.wait(dict(conflict, mergeable="UNKNOWN", mergeStateStatus="UNKNOWN"), conflict)
            self.assertEqual(code, 6, text)
            self.assertIn("conflict", text)
        # What GitHub still says about the commit before.
        self.assertEqual(self.wait(conflict, [run()])[0], 0)

    def test_only_the_last_commit_counts(self):
        old = {"headRefOid": "0" * 40, "statusCheckRollup": [run(conclusion="FAILURE")]}
        self.assertEqual(self.wait(old, [run()])[0], 0)
        code, text = self.wait(old)
        self.assertEqual(code, 5)
        self.assertIn("push", text)

    def test_a_push_while_it_waits_ends_it(self):
        code, text = self.wait([PENDING], {"headRefOid": "1" * 40, "statusCheckRollup": [run()]})
        self.assertEqual((code, self.looks), (5, 2), text)

    def test_no_check_at_all(self):
        for minutes in (None, 1):
            code, text = self.wait([], minutes=minutes)
            self.assertEqual(code, 3, text)
            self.assertIn("no check", text)

    def test_the_limit(self):
        for minutes in (None, 1):
            code, text = self.wait([PENDING], minutes=minutes, limit=10)
            self.assertEqual(code, 4, text)
            self.assertIn("ci / test", text)
            self.assertLess(self.minutes, (minutes or 10) + 1)

    def test_a_lost_connection_is_tried_again_and_a_lasting_one_is_said(self):
        self.assertEqual(self.wait(None, [PENDING], None, [run()])[0], 0)
        code, text = self.wait(None)
        self.assertEqual(code, 5)
        self.assertIn("error connecting", text)

    def test_its_own_trouble_is_no_failed_check(self):
        code, text = self.wait({"headRefOid": HEAD, "statusCheckRollup": ["what"]})
        self.assertEqual(code, 5, text)
        repo = Repo(CONVENTIONAL)
        self.addCleanup(repo.close)
        p = repo.script("checks.py", "12", cwd=repo.tmp.name, check=False)
        self.assertEqual(p.returncode, 5, p.stderr)

    def test_the_real_command(self):
        repo = Repo(CONVENTIONAL)
        self.addCleanup(repo.close)
        gh = Path(repo.tmp.name) / "bin/gh"
        gh.parent.mkdir()
        reply = {"headRefOid": repo.git("rev-parse", "HEAD"), "statusCheckRollup": [run(conclusion="FAILURE")]}
        gh.write_text("#!/bin/sh\n[ \"$1 $2 $3\" = 'pr view 12' ] && echo '%s'\n" % json.dumps(reply))
        gh.chmod(0o755)
        repo.env["PATH"] = "%s:%s" % (gh.parent, os.environ["PATH"])
        p = repo.script("checks.py", "#12", check=False)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn("ci / test: failure https://", p.stdout)
        # Before a merge the user's folder stands somewhere else.
        elsewhere = reply["headRefOid"]
        repo.git("commit", "-q", "--allow-empty", "-m", "chore: go on")
        self.assertEqual(repo.script("checks.py", "12", "--first", "0", "--minutes", "0", check=False).returncode, 5)
        self.assertEqual(repo.script("checks.py", "12", "--head", elsewhere, check=False).returncode, 1)


if __name__ == "__main__":
    unittest.main()
