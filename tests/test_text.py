"""Text a person or Claude wrote reaches the records unchanged, whatever the shell would make of it."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import CONVENTIONAL, SCRIPTS, Repo  # noqa: E402

ODD = "Use `whoami` and $HOME, not \"$(date)\" | don't \\ escape"


class TextTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.addCleanup(self.repo.close)
        self.repo.setup_profile()
        self.run_folder = self.repo.root / ".autopilot/runs/notes"

    def tickets(self, line, text):
        """The way the skills write it: a quoted heredoc, through a real shell."""
        command = "'%s' '%s/tickets.py' %s --stdin <<'END_OF_TEXT'\n%s\nEND_OF_TEXT" % (
            sys.executable, SCRIPTS, line, text)
        p = subprocess.run(["sh", "-c", command], cwd=str(self.repo.root), env=self.repo.env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.strip()

    def new(self, request="x"):
        self.tickets("new --slug notes --mode full --language en", "request: " + request)

    def test_a_request_is_kept_word_for_word(self):
        request = "Fix this 請修正:\n\n  %s\nrequest: a line that looks like a key\nnote: so does this" % ODD
        self.new(request)
        state = json.loads((self.run_folder / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(state["request"], request)
        self.assertIn(request, (self.run_folder / "request.md").read_text(encoding="utf-8"))

    def test_a_decision_stays_one_row_of_the_table(self):
        self.new()
        self.tickets("decide --by pm --review", "text: %s\nwhy: two\nlines\ninstead: `nothing`" % ODD)
        row = (self.run_folder / "decisions.md").read_text(encoding="utf-8").splitlines()[-1]
        self.assertIn("| %s | two lines | `nothing` | **yes** |" % ODD.replace("|", "\\|"), row)
        self.assertEqual(json.loads(self.repo.script("tickets.py", "show").stdout)["decisions_for_review"], 1)

    def test_steps_titles_and_notes_too(self):
        self.new()
        self.tickets("stage plan", "next: Build `E01-S01`\nnote: $5 left")
        state = json.loads((self.run_folder / "run.json").read_text(encoding="utf-8"))
        self.assertEqual((state["next"], state["history"][-1]["note"]), ("Build `E01-S01`", "$5 left"))
        self.tickets("add epic", "title: Notes")
        self.tickets("add story --epic E01", "title: Export: `csv`\n  and more")
        self.tickets("mark E01-S01 done", "note: 3 tests, `make`\npassed")
        story = json.loads(self.repo.script("tickets.py", "show").stdout)["items"][1]
        self.assertEqual((story["title"], story["status"]), ("Export: `csv` and more", "done"))
        self.assertIn("done: 3 tests, `make` passed\n", (self.run_folder / story["file"]).read_text(encoding="utf-8"))

    def test_every_bug_on_a_route(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s1"
        self.assertEqual(self.tickets("route --language en", "stop: fix-1=`Total` is $0\nstop: fix-2=Slow"), "2 stop(s)")
        flight = json.loads((self.repo.root / ".git/autopilot/flights/s1.json").read_text(encoding="utf-8"))
        self.assertEqual([s["name"] for s in flight["view"]["stops"]], ["`Total` is $0", "Slow"])

    def test_a_key_is_known_without_a_space_and_with_a_full_width_colon(self):
        self.new()
        self.tickets("decide --by pm", "text：用 `x`\nwhy:short\ninstead： 不做")
        row = (self.run_folder / "decisions.md").read_text(encoding="utf-8").splitlines()[-1]
        self.assertIn("| 用 `x` | short | 不做 | no |", row)

    def test_a_key_given_twice_is_refused_not_guessed(self):
        self.new()
        p = self.repo.script("tickets.py", "decide", "--by", "pm", "--stdin", check=False,
                             stdin="text: Two reasons\nwhy: the first\nwhy: the second\n")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("`why:` starts two lines", p.stderr)
        p = self.repo.script("tickets.py", "decide", "--by", "pm", "--stdin",
                             stdin="text: Two reasons\n why: a line of the text\nwhy: the real one\n")
        row = (self.run_folder / "decisions.md").read_text(encoding="utf-8").splitlines()[-1]
        self.assertIn("| Two reasons why: a line of the text | the real one |", row)

    def test_what_is_missing_or_unknown_is_said(self):
        p = self.repo.script("tickets.py", "new", "--slug", "notes", "--mode", "full", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("request", p.stderr)
        p = self.repo.script("tickets.py", "decide", "--by", "pm", "--stdin", stdin="Decision: x\n", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("text:", p.stderr)


if __name__ == "__main__":
    unittest.main()
