"""checks.py against a gh that answers from a list, one answer per look."""

import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import CONVENTIONAL, Repo  # noqa: E402

GH = """#!/bin/sh
n=$(cat "%(dir)s/looks" 2>/dev/null || echo 0)
n=$((n + 1))
echo $n > "%(dir)s/looks"
while [ $n -gt 1 ] && [ ! -f "%(dir)s/answer-$n" ]; do n=$((n - 1)); done
if [ -f "%(dir)s/answer-$n.broken" ]; then echo "error connecting to api.github.com" >&2; exit 1; fi
cat "%(dir)s/answer-$n"
"""


def run(name="test", status="COMPLETED", conclusion="SUCCESS", number=1, started="2026-12-22T05:05:22Z"):
    return {"__typename": "CheckRun", "name": name, "workflowName": "ci", "status": status, "conclusion": conclusion,
            "startedAt": started, "detailsUrl": "https://github.com/o/r/actions/runs/%d/job/1" % number}


def status(state, context="jenkins"):
    return {"__typename": "StatusContext", "context": context, "state": state, "targetUrl": "https://ci/1"}


PENDING = run(status="IN_PROGRESS", conclusion="")


class ChecksTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.addCleanup(self.repo.close)
        self.dir = Path(self.repo.tmp.name)
        (self.dir / "bin").mkdir()
        gh = self.dir / "bin/gh"
        gh.write_text(GH % {"dir": self.dir})
        gh.chmod(0o755)
        self.repo.env["PATH"] = "%s:%s" % (gh.parent, os.environ["PATH"])
        self.head = self.repo.git("rev-parse", "HEAD")

    def wait(self, *answers, first="0.05", minutes="0.1"):
        """Exit code and output; each answer is a list of checks, a dict for the whole reply, or None for an error."""
        for n, answer in enumerate(answers, 1):
            reply = answer if isinstance(answer, dict) else {"headRefOid": self.head, "statusCheckRollup": answer}
            (self.dir / ("answer-%d" % n)).write_text(json.dumps(reply))
            if answer is None:
                (self.dir / ("answer-%d.broken" % n)).write_text("")
        p = self.repo.script("checks.py", "12", "--every", "0.02", "--first", first, "--minutes", minutes, check=False)
        return p.returncode, p.stdout + p.stderr

    def looks(self):
        return int((self.dir / "looks").read_text())

    def test_it_waits_for_the_first_check_and_then_for_all(self):
        code, text = self.wait([], [], [PENDING, status("PENDING")], [run(), status("PENDING")],
                               [run(), status("SUCCESS"), run("docs", conclusion="SKIPPED", number=2)])
        self.assertEqual(code, 0, text)
        self.assertIn("3 checks passed", text)
        self.assertGreater(self.looks(), 5)

    def test_a_second_workflow_that_starts_late_still_counts(self):
        code, text = self.wait([run()], [run(), run("e2e", status="QUEUED", conclusion="", number=2)],
                               [run(), run("e2e", conclusion="FAILURE", number=2)])
        self.assertEqual(code, 1, text)

    def test_the_first_failure_ends_it_with_name_and_link(self):
        code, text = self.wait([PENDING, run("lint", conclusion="FAILURE", number=7)])
        self.assertEqual(code, 1)
        self.assertIn("ci / lint: failure https://github.com/o/r/actions/runs/7/job/1", text)
        self.assertEqual(self.wait([status("ERROR")])[0], 1)

    def test_a_check_that_was_run_again_counts_once(self):
        again = run(started="2026-12-22T06:00:00Z")
        code, text = self.wait([run(conclusion="FAILURE"), again])
        self.assertEqual(code, 0, text)

    def test_only_the_last_commit_counts(self):
        old = {"headRefOid": "0" * 40, "statusCheckRollup": [run(conclusion="FAILURE")]}
        self.assertEqual(self.wait(old, [run()])[0], 0)
        (self.dir / "answer-2").unlink()
        (self.dir / "looks").unlink()
        code, text = self.wait(old, first="0.005")
        self.assertEqual(code, 5)
        self.assertIn("push", text)

    def test_a_push_while_it_waits_ends_it(self):
        code, text = self.wait([PENDING], {"headRefOid": "1" * 40, "statusCheckRollup": [run()]})
        self.assertEqual(code, 5, text)

    def test_no_check_at_all_is_not_a_failure(self):
        code, text = self.wait([], first="0.005")
        self.assertEqual(code, 3)
        self.assertIn("no check", text)

    def test_the_limit(self):
        code, text = self.wait([PENDING], minutes="0.004")
        self.assertEqual(code, 4)
        self.assertIn("ci / test", text)

    def test_a_lost_connection_is_tried_again_and_a_lasting_one_is_said(self):
        self.assertEqual(self.wait(None, [PENDING], None, [run()])[0], 0)
        for f in self.dir.glob("answer-*"):
            f.unlink()
        (self.dir / "looks").unlink()
        code, text = self.wait(None, first="0.005")
        self.assertEqual(code, 5)
        self.assertIn("error connecting", text)


if __name__ == "__main__":
    unittest.main()
