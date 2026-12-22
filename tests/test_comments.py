"""comments.py against a GitHub that answers from a table."""

import contextlib
import io
import json
import subprocess
import sys
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts scripts/ on the path)

import comments
import scan


def said(who, when, body, **more):
    return dict({"user": {"login": who}, "created_at": when, "body": body, "html_url": "https://x/" + when}, **more)


REVIEWS = [{"user": {"login": "ana"}, "submitted_at": "2026-12-02", "state": "CHANGES_REQUESTED", "body": "See below", "html_url": "u"},
           {"user": {"login": "ben"}, "submitted_at": None, "state": "PENDING", "body": "", "html_url": "u"}]
LINES = [said("ben", "2026-12-05", "Agreed", id=8, path="a.py", line=None, original_line=4, in_reply_to_id=7),
         said("ana", "2026-12-02", "Off by one\n`$(rm)` 「x」", id=7, path="a.py", line=9, original_line=4)]


class CommentsTest(unittest.TestCase):
    def ask(self, pr="12", reviews="[]", talk="[]", lines="[]", origin="git@github.com:o/r.git"):
        """(exit code or message, what was printed); an answer of None is an error of gh."""
        self.calls = []

        def gh(args, **_):
            self.calls.append(args)
            path = next(a for a in args if a.startswith("repos/"))
            answer = lines if "/pulls/12/comments" in path else reviews if "/reviews" in path else talk
            return subprocess.CompletedProcess(args, int(answer is None), answer or "", "HTTP 404: Not Found")
        out = io.StringIO()
        with mock.patch.object(comments.subprocess, "run", gh), mock.patch.object(scan, "git", lambda *_, **__: origin), mock.patch.object(sys, "argv", ["comments.py", pr]), \
                contextlib.redirect_stdout(out):
            try:
                comments.main()
                return 0, json.loads(out.getvalue())
            except SystemExit as e:
                return e.code, out.getvalue()

    def test_everything_is_there_oldest_first(self):
        code, told = self.ask(reviews=json.dumps(REVIEWS), lines=json.dumps(LINES),
                              talk=json.dumps([said("cy", "2026-12-04", "b"), said("cy", "2026-12-03", "a")]))
        self.assertEqual(code, 0)
        self.assertEqual([(r["author"], r["state"], r["body"]) for r in told["reviews"]], [("ana", "CHANGES_REQUESTED", "See below")])
        self.assertEqual([c["body"] for c in told["comments"]], ["a", "b"])
        first, second = told["line_comments"]
        self.assertEqual((first["id"], first["path"], first["line"], first["outdated"], first["in_reply_to"]), (7, "a.py", 9, False, None))
        self.assertEqual(first["body"], LINES[1]["body"])
        self.assertEqual((second["line"], second["outdated"], second["in_reply_to"]), (4, True, 7))

    def test_every_page_counts_however_gh_joins_them(self):
        pages = json.dumps([LINES[0]]) + json.dumps([LINES[1]])
        self.assertEqual(len(self.ask(lines=pages)[1]["line_comments"]), 2)

    def test_it_only_reads(self):
        self.ask()
        self.assertEqual(len(self.calls), 3)
        for args in self.calls:
            self.assertEqual(args[args.index("--method") + 1], "GET")
            self.assertIn("--paginate", args)

    def test_the_github_that_origin_names_is_asked(self):
        for origin, host in (("git@github.com:o/r.git", "github.com"), ("git@github.com-work:o/r.git", "github.com"),
                             ("ssh://git@ssh.github.com:443/o/r.git", "github.com"), ("https://ghe.corp.com/o/r.git", "ghe.corp.com"),
                             ("git@ghe.corp.com:o/r.git", "ghe.corp.com"), ("ssh://git@ghe.corp.com:2222/o/r", "ghe.corp.com"),
                             ("https://me:x@ghe.corp.com:8443/o/r", "ghe.corp.com"), ("/srv/r.git", None), ("", None)):
            self.assertEqual(self.ask(origin=origin)[0], 0)
            for args in self.calls:
                self.assertEqual(args[args.index("--hostname") + 1] if "--hostname" in args else None, host, origin)

    def test_a_part_that_cannot_be_read_is_no_answer(self):
        code, printed = self.ask(reviews=json.dumps(REVIEWS), lines=None)
        self.assertIn("HTTP 404", code)
        self.assertEqual(printed, "")
        self.assertIn("gh", self.ask(lines="<html>")[0])

    def test_only_a_number_is_a_pull_request(self):
        self.assertEqual(self.ask("#12")[0], 0)
        for bad in ("12/../../x", "https://github.com/o/r/pull/12", "feature"):
            self.assertNotEqual(self.ask(bad)[0], 0)
            self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
