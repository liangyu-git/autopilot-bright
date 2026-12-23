"""Saving the answers: a new setting after an update, one profile for the team and one for the machine."""

import json
import os
import unittest
from unittest import mock

from helpers import CONVENTIONAL, Repo

import scan


class ProfileCase(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL, {"package.json": '{"scripts": {"test": "node t"}}'})
        self.local = self.repo.root / ".git/autopilot/profile.json"
        self.shared = self.repo.root / ".autopilot/profile.json"

    def tearDown(self):
        self.repo.close()

    def write(self, *args, check=True, **sets):
        pairs = [x for key, value in sets.items() for x in ("--set", key.replace("__", ".") + "=" + json.dumps(value))]
        return self.repo.script("config.py", "write", *args, *pairs, check=check)

    def get(self, key):
        out = self.repo.script("config.py", "get", key).stdout.strip()
        return out

    def read(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def change(self, path, edit):
        data = self.read(path)
        edit(data)
        path.write_text(json.dumps(data), encoding="utf-8")


class NewSettingTest(ProfileCase):
    def test_a_setting_of_a_new_version_can_be_added(self):
        self.repo.setup_profile()
        self.change(self.local, lambda p: (p.pop("flight"), p.pop("notes"), p["goal"].pop("max_continues"), p["pr"].update(draft=False)))
        out = self.write("--from", "profile", flight__motion=False).stdout
        saved = self.read(self.local)
        self.assertEqual((saved["flight"]["motion"], saved["flight"]["enabled"], saved["notes"], saved["goal"]["max_continues"]),
                         (False, True, "", 40))
        self.assertFalse(saved["pr"]["draft"], "an answer stays")
        for name in ("flight", "notes", "goal.max_continues"):
            self.assertIn(name, out)
        self.assertNotIn("new settings", self.write("--from", "profile").stdout)

    def test_a_typo_is_still_no_setting(self):
        self.repo.setup_profile()
        for key in ("flihgt", "flight__moton", "flight__motion__x"):
            out = self.write("--from", "profile", check=False, **{key: True})
            self.assertIn("no such key", out.stderr)

    def test_a_value_of_the_wrong_kind_is_named(self):
        self.repo.setup_profile()
        for key, value, words in (("verify", ["npm test"], 'npm test'), ("verify", "npm test", "verify"), ("ci", True, "ci"),
                                  ("team", ["Ava"], "team"), ("commit", "plain", "commit")):
            out = self.write("--from", "profile", check=False, **{key: value})
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("profile not saved", out.stderr)
            self.assertIn(words, out.stderr)


class TheirsToAllowTest(ProfileCase):
    def test_a_never_that_nobody_chose_is_a_question_now(self):
        self.repo.setup_profile()
        self.assertEqual((self.get("paid_calls"), self.get("deploy")), ("ask", "ask"))
        self.change(self.local, lambda p: p.update(version=2, paid_calls="never", deploy="never"))
        self.assertEqual((self.get("paid_calls"), self.get("deploy")), ("ask", "ask"))
        self.write("--from", "profile", deploy="never")
        self.assertEqual((self.get("paid_calls"), self.get("deploy")), ("ask", "never"), "from here on it is an answer")
        self.write("--from", "profile", paid_calls="allowed")
        self.assertEqual((self.get("paid_calls"), self.get("deploy")), ("allowed", "never"))
        self.assertIn("paid_calls must be", self.write("--from", "profile", check=False, paid_calls="yes").stderr)


class TeamProfileTest(ProfileCase):
    def setUp(self):
        super().setUp()
        self.repo.script("scan.py", "--no-network", "--save")
        self.write("--from", "defaults", "--scope", "shared", user="alice")

    def test_a_name_never_goes_into_the_shared_profile(self):
        self.assertNotIn("user", self.read(self.shared))
        self.assertEqual(self.get("user"), "alice")
        self.write("--from", "profile", "--scope", "shared", pr__draft=False)
        self.assertNotIn("user", self.read(self.shared))

    def test_a_language_is_each_persons_own(self):
        self.assertEqual(self.get("language"), "null")
        self.write("--from", "profile", "--scope", "shared", language="zh-Hant", pr__draft=False)
        self.assertNotIn("language", self.read(self.shared))
        self.assertEqual(self.get("language"), "zh-Hant")
        self.write("--from", "profile", "--scope", "local", icons="ascii")
        self.write("--from", "defaults", "--scope", "shared")
        self.assertEqual(self.get("language"), "zh-Hant", "it stays through every other change")
        self.change(self.shared, lambda p: p.update(language="de"))
        self.write("--from", "profile", language=None)
        self.assertEqual(self.get("language"), "null", "nobody speaks for a teammate")
        out = self.write("--from", "profile", check=False, language=["en"])
        self.assertIn("language must be", out.stderr)

    def test_a_teammate_gets_a_name_of_their_own(self):
        self.change(self.shared, lambda p: p.update(user="alice"))  # as 0.3 saved it
        self.local.unlink()
        self.repo.git("config", "user.name", "Bob Tan")
        self.assertEqual(self.get("user"), "bob")

    def old_team(self):
        """The shared profile as 0.3.2 saved it, in a clone where nobody answered anything."""
        self.change(self.shared, lambda p: p.update(user="alice", version=1, worktree_dir=str(self.repo.root.parent / "tasks")))
        self.local.unlink()
        self.repo.git("config", "user.name", "Bob Tan")

    def start(self):
        return json.loads(self.repo.script("task.py", "start", "login").stdout)

    def test_a_task_goes_on_under_the_name_it_was_started_with(self):
        self.old_team()
        self.repo.git("push", "-q", "origin", "main:refs/heads/dev/alice/autopilot-login")  # nobody fetched it here
        started = self.start()
        self.assertEqual((started["branch"], started["resumed"]), ("dev/alice/autopilot-login", True))
        rules = json.loads(self.repo.script("config.py", "permissions").stdout)["allow"]
        self.assertIn("Bash(git push -q origin HEAD:dev/alice/autopilot-*)", rules)
        self.write("--from", "profile", "--scope", "shared", pr__draft=False)
        self.assertNotIn("user", self.read(self.local), "it is not this person's name")
        self.assertEqual(self.get("user"), "alice")
        self.write("--from", "profile", "--scope", "local", icons="ascii")
        self.assertNotIn("user", self.read(self.local))
        self.repo.script("task.py", "finish", "login", "--delete-branch")
        self.repo.git("push", "-q", "origin", ":dev/alice/autopilot-login")
        self.assertEqual(self.get("user"), "bob")
        self.write("--from", "profile", "--scope", "shared")
        self.assertNotIn("user", self.read(self.shared))

    def test_without_such_a_branch_everybody_has_a_name_of_their_own(self):
        self.old_team()
        self.repo.git("push", "-q", "origin", "main:refs/heads/x/dev/alice/autopilot-login", "main:refs/heads/dev/alice/mine")
        self.assertEqual(self.start()["branch"], "dev/bob/autopilot-login")
        self.repo.git("config", "user.name", "Robert Tan")
        self.assertEqual(self.get("user"), "bob", "a name does not change under a task")

    def test_the_scan_and_the_profile_find_the_same_name(self):
        self.old_team()
        self.change(self.shared, lambda p: p.pop("user"))
        self.repo.git("remote", "set-url", "origin", "https://github.com/team/app")
        folder = self.repo.root.parent / "bin"
        folder.mkdir()
        (folder / "gh").write_text('#!/bin/sh\n[ "$1 $2" = "api user" ] && echo \'{"login": "bob-corp"}\' && exit\nexit 1\n')
        (folder / "gh").chmod(0o755)
        self.repo.env["PATH"] = "%s:%s" % (folder, self.repo.env["PATH"])
        self.assertEqual(self.get("user"), "bob-corp")
        with mock.patch.dict(os.environ, self.repo.env):
            self.assertEqual(scan.account(self.repo.root), "bob-corp")
            self.assertEqual(scan.account(self.repo.root, online=False), "bob")
            for name, clean in (("O'Neil Pat", "oneil"), ("..a..b. C", "a.b"), ("???", "me"), ("\u738b\u5c0f\u660e", "\u738b\u5c0f\u660e")):
                self.repo.git("config", "user.name", name)
                self.assertEqual(scan.account(self.repo.root, online=False), clean)

    def test_what_a_machine_keeps_beside_the_team_is_only_what_differs(self):
        self.write("--from", "profile", "--scope", "local", pr__draft=False)
        self.assertEqual(sorted(self.read(self.local)), ["pr", "user", "version"])
        self.change(self.shared, lambda p: p.update(base_branch="develop"))
        self.assertEqual(self.get("base_branch"), "develop")
        self.write("--from", "profile", "--scope", "local", icons="ascii")
        self.assertEqual(sorted(self.read(self.local)), ["icons", "pr", "user", "version"])
        self.assertEqual(self.get("base_branch"), "develop")
        self.write("--from", "profile", "--scope", "local", icons="emoji")
        self.assertNotIn("icons", self.read(self.local), "the same as the team again")

    def test_a_change_for_the_team_takes_nothing_from_the_machine(self):
        self.write("--from", "profile", "--scope", "local", icons="ascii")
        self.write("--from", "profile", "--scope", "shared", base_branch="main", pr__draft=False)
        self.assertEqual(self.read(self.shared)["icons"], "emoji")
        self.assertEqual(self.get("icons"), "ascii")
        self.assertEqual(self.get("pr.draft"), "false")

    def test_the_stop_hook_follows_the_team_where_the_machine_says_nothing(self):
        self.write("--from", "profile", "--scope", "shared", goal__enabled=False)
        self.assertNotIn("goal", self.read(self.local))
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.repo.script("tickets.py", "new", "--slug", "q", "--mode", "quick", "--request", "Add")
        event = json.dumps({"session_id": "s-1", "cwd": str(self.repo.root), "background_tasks": []})
        self.assertEqual(self.repo.script("hooks.py", "stop", stdin=event).stdout, "")
        self.write("--from", "profile", "--scope", "shared", goal__enabled=True)
        self.assertIn("block", self.repo.script("hooks.py", "stop", stdin=event).stdout)

    def test_new_answers_for_the_team_are_not_hidden_by_old_ones(self):
        self.shared.unlink()
        self.write("--from", "defaults", icons="ascii", user="alice")
        self.write("--from", "defaults", "--scope", "shared", pr__draft=False)
        self.assertEqual((self.get("icons"), self.get("pr.draft"), self.get("user")), ("emoji", "false", "alice"))

    def test_answers_can_be_handed_to_the_team_later(self):
        self.shared.unlink()
        self.write("--from", "defaults", icons="ascii", user="alice")
        self.write("--from", "profile", "--scope", "shared")
        self.assertEqual(self.read(self.shared)["icons"], "ascii")
        self.assertEqual(sorted(self.read(self.local)), ["user", "version"], "the machine follows the team from here on")


if __name__ == "__main__":
    unittest.main()
