"""Which hooks the rehearsal runs: the ones Claude Code itself would run for a command."""

import json
import unittest

from helpers import CONVENTIONAL, Repo

import rehearse


class MatcherTest(unittest.TestCase):
    def test_a_matcher_is_a_list_of_names_or_a_regular_expression(self):
        for matcher in ("", "*", "Bash", "Edit|Bash", "Edit, Bash", "Bash.*", "^Bash$", ".*", "^(Bash|Edit)$"):
            self.assertTrue(rehearse.matches_bash(matcher), matcher)
        for matcher in ("Edit", "Edit|Write", "BashOutput", "^Notebook", "mcp__.*"):
            self.assertFalse(rehearse.matches_bash(matcher), matcher)
        self.assertTrue(rehearse.matches_bash("(?<x>Bash"), "one Python cannot read is not ruled out")


class IfTest(unittest.TestCase):
    def runs(self, rule, command):
        return rehearse.applies({"if": rule}, command)

    def test_no_condition_always_runs(self):
        self.assertTrue(rehearse.applies({}, "git status"))
        self.assertTrue(self.runs("Bash", "git status"))
        self.assertTrue(self.runs("Bash(*)", "git status"))

    def test_a_condition_on_another_tool_never_runs(self):
        self.assertFalse(self.runs("Edit(*.ts)", "git status"))

    def test_a_pattern_is_held_against_each_part_of_the_command(self):
        self.assertTrue(self.runs("Bash(git push *)", "git push -q origin HEAD:x"))
        self.assertTrue(self.runs("Bash(git push:*)", "git push -q origin HEAD:x"))
        self.assertTrue(self.runs("Bash(git *)", "FOO=bar git push"))
        self.assertTrue(self.runs("Bash(git *)", "npm test && git push"))
        self.assertTrue(self.runs("Bash(ls *)", "ls"), "a last ` *` also matches the bare command")
        self.assertFalse(self.runs("Bash(git push *)", "git fetch -q origin main"))
        self.assertFalse(self.runs("Bash(ls *)", "lsof"))
        self.assertFalse(self.runs("Bash(rm *)", "echo 'a && rm -rf b'"))

    def test_what_the_shell_fills_in_is_looked_into_or_not_ruled_out(self):
        self.assertTrue(self.runs("Bash(rm *)", "echo $(rm -rf /)"))
        self.assertFalse(self.runs("Bash(rm *)", "echo $(date)"))
        self.assertTrue(self.runs("Bash(git push *)", "echo $(date)"))

    def test_the_text_of_a_commit_message_is_no_command(self):
        self.assertFalse(self.runs("Bash(rm *)", "git commit -q -F - <<'EOF'\nfeat: x\n\nrm old files\nEOF"))
        self.assertTrue(self.runs("Bash(rm *)", "cat <<'EOF'\nx\nEOF\nrm y"))


class RehearsalTest(unittest.TestCase):
    def rehearse(self, handler, matcher="Bash", local=None):
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile(verify=[])
            (repo.root / ".claude").mkdir()
            (repo.root / ".claude/settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
                {"matcher": matcher, "hooks": [dict({"type": "command"}, **handler)]}]}}))
            if local:
                (repo.root / ".claude/settings.local.json").write_text(json.dumps(local))
            out = json.loads(repo.script("rehearse.py", "--json", check=False).stdout)
            return [r["purpose"] for r in out["stopping"]]
        finally:
            repo.close()

    def test_a_hook_behind_a_regular_expression_is_rehearsed(self):
        self.assertIn("commit", self.rehearse({"command": "exit 2"}, matcher="Bash.*"))

    def test_a_hook_with_a_condition_stops_only_what_it_names(self):
        self.assertEqual(self.rehearse({"command": "exit 2", "if": "Bash(gh pr ready *)"}), ["mark ready"])

    def test_a_hook_that_cannot_stop_anything_stops_nothing(self):
        self.assertEqual(self.rehearse({"command": "exit 2", "async": True}), [])
        self.assertEqual(self.rehearse({"command": "exit 2"}, local={"disableAllHooks": True}), [])

    def test_a_hook_started_without_a_shell_gets_its_arguments(self):
        self.assertIn("commit", self.rehearse({"command": "sh", "args": ["-c", "exit 2"]}))


if __name__ == "__main__":
    unittest.main()
