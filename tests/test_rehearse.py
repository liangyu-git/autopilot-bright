"""Which hooks the rehearsal runs: the ones Claude Code itself would run for a command."""

import json
import time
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


class FormsTest(unittest.TestCase):
    def test_every_command_of_git_a_run_needs_is_rehearsed(self):
        commands = " ; ".join(command for _, command in rehearse.forms({}, None))
        for words in ("task.py rebase", "git merge-tree --write-tree "):
            self.assertIn(words, commands)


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

    def test_what_stands_before_a_command_is_looked_past(self):
        for command in ("A='x y' git push", 'A="x \\" y" B=2 git push', "timeout 60 git push", "timeout -k 5 -s KILL 1m git push",
                        "time -p git push", "nice -n 10 git push", "nohup git push", "stdbuf -oL git push",
                        "command git push", "builtin git push", "FOO=1 timeout 5 git push", "(cd app && git push)",
                        "npm test 2>&1; git push 2>&1"):
            self.assertTrue(self.runs("Bash(git push *)", command), command)
            self.assertFalse(self.runs("Bash(git fetch *)", command), command)
        self.assertTrue(self.runs("Bash(timeout *)", "timeout 60 npm test"))
        self.assertTrue(self.runs("Bash(npm test)", "npm test 2>&1"))

    def test_a_command_that_cannot_be_taken_apart_runs_the_hook(self):
        for command in ("echo 'open", 'echo "open', "if true; then x; fi", "for f in a b; do x; done", "[[ -f a ]] && x",
                        "diff <(a) <(b)", "f() { x; }", "bash -c 'git push'", "eval x", "env A=1 git push", "xargs git push"):
            self.assertTrue(self.runs("Bash(git push *)", command), command)

    def test_what_the_shell_fills_in_is_looked_into_or_not_ruled_out(self):
        self.assertTrue(self.runs("Bash(rm *)", "echo $(rm -rf /)"))
        self.assertFalse(self.runs("Bash(rm *)", "echo $(date)"))
        self.assertTrue(self.runs("Bash(git push *)", "echo $(date)"))

    def test_the_text_of_a_commit_message_is_no_command(self):
        self.assertFalse(self.runs("Bash(rm *)", "git commit -q -F - <<'EOF'\nfeat: x\n\nrm old files\nEOF"))
        self.assertTrue(self.runs("Bash(rm *)", "cat <<'EOF'\nx\nEOF\nrm y"))


class PatienceTest(unittest.TestCase):
    def test_a_hook_may_take_ten_minutes_but_the_rehearsal_does_not_wait_that_long(self):
        hook = {"command": "sleep 5", "args": None, "timeout": 600, "onFailure": None}
        patience, rehearse.PATIENCE = rehearse.PATIENCE, 0.2
        try:
            self.assertEqual(rehearse.run_hook(hook, "x", "."), ("ask", "no answer within 0.2 seconds"))
            started = time.time()
            rehearse.run_hook(hook, "y", ".")
            self.assertLess(time.time() - started, 0.1, "it is not asked again")
        finally:
            rehearse.PATIENCE = patience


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

    def test_a_hook_that_fails_stops_only_when_it_says_so(self):
        for command in ("exit 1", "no-such-program", "echo '{ broken'"):
            self.assertEqual(self.rehearse({"command": command}), [], command)
            self.assertIn("commit", self.rehearse({"command": command, "onFailure": "block"}), command)
        self.assertIn("commit", self.rehearse({"command": "no-such-program", "args": [], "onFailure": "block"}))
        self.assertEqual(self.rehearse({"command": "echo fine", "onFailure": "block"}), [])

    def test_a_hook_that_times_out_stops_only_when_it_says_so(self):
        self.assertEqual(self.rehearse({"command": "sleep 5", "timeout": 1}), [])
        self.assertIn("start a task", self.rehearse({"command": "sleep 5", "timeout": 1, "onFailure": "block"}))

    def test_a_hook_started_without_a_shell_gets_its_arguments(self):
        self.assertIn("commit", self.rehearse({"command": "sh", "args": ["-c", "exit 2"]}))


if __name__ == "__main__":
    unittest.main()
