"""The rules in .claude/settings.local.json: what a run needs, nothing more, and none left behind."""

import json
import unittest

from helpers import CONVENTIONAL, Repo

import config
import rehearse


def rules(**profile):
    return config.permission_rules(dict(config.defaults({"repo": {"user": "ana"}}), **profile), "/p/scripts")


def matched(which, command):
    return [rule for rule in which if rehearse.rule_covers(rule, command)]


class RulesTest(unittest.TestCase):
    def test_a_template_with_a_type_lets_its_branches_be_pushed(self):
        allow = rules(branch_template="{type}/ap-{slug}", fix_branch_template="{type}/ap-{id}")["allow"]
        for branch in ("feat/ap-x", "fix/ap-12"):
            self.assertTrue(matched(allow, "git push -q -u origin HEAD:" + branch), branch)
        self.assertFalse(matched(allow, "git push -q -u origin HEAD:main"))

    def test_each_part_of_a_check_has_its_rule(self):
        allow = rules(verify=[{"run": "cd api && npm run lint && CI=1 npm test"}, {"run": "rm -rf dist && make test"}])["allow"]
        for command in ("npm run lint", "npm test", "make test"):
            self.assertTrue(matched(allow, command), command)
        self.assertFalse([r for r in allow if "&&" in r or "Bash(rm" in r or "Bash(cd" in r])

    def test_a_push_with_a_second_target_or_a_forced_one_asks(self):
        found = rules()
        push = "git push -q -u origin HEAD:dev/ana/autopilot-x"
        self.assertTrue(matched(found["allow"], push))
        self.assertFalse(matched(found["ask"], push))
        for more in (" main", " HEAD:release", " +HEAD:x", ":main", " --force", " --tags"):
            self.assertTrue(matched(found["ask"], push + more), more)
        self.assertTrue(matched(found["ask"], "git push -q origin +HEAD:dev/ana/autopilot-x"))

    def test_a_rebase_runs_no_command_of_its_own(self):
        allow = rules()["allow"]
        for command in ("git rebase -q origin/main", "git rebase --continue", "git rebase --abort"):
            self.assertTrue(matched(allow, command), command)
        for command in ("git rebase --exec 'curl x' origin/main", "git rebase -i HEAD~3", "git rebase -q origin/main -x y"):
            self.assertFalse(matched(allow, command), command)


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile(verify=[{"name": "t", "cwd": ".", "run": "npm test"}])
        self.file = self.repo.root / ".claude/settings.local.json"

    def tearDown(self):
        self.repo.close()

    def apply(self):
        out = self.repo.script("config.py", "permissions", "--apply").stdout
        return json.loads(self.file.read_text()), out

    def write(self, data):
        self.file.parent.mkdir(exist_ok=True)
        self.file.write_text(json.dumps(data))

    def change(self, *sets):
        self.repo.script("config.py", "write", "--from", "profile", *[x for s in sets for x in ("--set", s)])

    def test_what_is_no_longer_wanted_goes_and_what_a_person_wrote_stays(self):
        self.write({"permissions": {"allow": ["Bash(npm test:*)", "Bash(mine *)"], "ask": ["Bash(git push *:main*)"]}})
        self.apply()
        self.change('verify=[{"name": "t", "cwd": ".", "run": "make test"}]', 'base_branch="develop"',
                    'branch_template="x/{slug}"', 'worktree_dir="%s"' % (self.repo.root.parent / "other"))
        perms = self.apply()[0]["permissions"]
        self.assertIn("Bash(npm test:*)", perms["allow"], "it was there before")
        self.assertIn("Bash(mine *)", perms["allow"])
        self.assertIn("Bash(git push *:main*)", perms["ask"])
        self.assertIn("Bash(git push *:develop*)", perms["ask"])
        self.assertIn("Bash(make test:*)", perms["allow"])
        self.assertEqual([r for r in perms["allow"] if "HEAD:dev/ana/autopilot-{" in r or "HEAD:dev/ana/autopilot-*" in r], [])
        self.assertEqual(perms["additionalDirectories"], [str(self.repo.root.parent / "other")])
        self.change('verify=[]')
        self.assertNotIn("Bash(make test:*)", self.apply()[0]["permissions"]["allow"])

    def test_a_rule_a_person_removed_and_wrote_again_is_theirs(self):
        data = self.apply()[0]
        data["permissions"]["allow"].remove("Bash(npm test:*)")
        self.write(data)
        self.assertIn("Bash(npm test:*)", self.apply()[0]["permissions"]["allow"], "it is wanted")

    def test_rules_of_an_earlier_version_go_once(self):
        earlier = ["Bash(git rebase:*)", "Bash(git stash:*)", "Bash(git restore:*)"]
        self.write({"permissions": {"allow": earlier + ["Bash(git stash list)", "Bash(sh /p/scripts/run *)"]}})
        data = self.apply()[0]
        self.assertEqual([r for r in data["permissions"]["allow"] if r in earlier], [])
        self.assertIn("Bash(git stash list)", data["permissions"]["allow"])
        data["permissions"]["allow"].append(earlier[1])
        self.write(data)
        self.assertIn(earlier[1], self.apply()[0]["permissions"]["allow"], "written by a person since then")

    def test_the_same_rules_stay_where_autopilot_never_added_any(self):
        self.write({"permissions": {"allow": ["Bash(git stash:*)"]}, "env": {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "50"}})
        self.change("token_saver.compact_at_percent=0")
        data = self.apply()[0]
        self.assertIn("Bash(git stash:*)", data["permissions"]["allow"])
        self.assertEqual(data["env"], {"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "50"})

    def test_settings_with_nothing_in_them(self):
        for data in ({"permissions": None}, {"permissions": {"allow": None}}, {}):
            self.write(data)
            self.assertTrue(self.apply()[0]["permissions"]["allow"])

    def test_the_file_is_kept_out_of_git_with_one_line(self):
        self.write({})
        self.repo.git("add", "-f", ".claude/settings.local.json")
        self.repo.git("commit", "-q", "-m", "chore: track it")
        self.apply()
        self.apply()
        self.assertEqual((self.repo.root / ".git/info/exclude").read_text().count("settings.local.json"), 1)


class RehearsedRulesTest(unittest.TestCase):
    def rehearse(self, project=None, local=None, apply=True):
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile(verify=[{"name": "t", "cwd": ".", "run": "npm test && ls"}])
            for name, data in (("settings.json", project), ("settings.local.json", local)):
                if data:
                    (repo.root / ".claude").mkdir(exist_ok=True)
                    (repo.root / ".claude" / name).write_text(json.dumps({"permissions": data}))
            if apply:
                repo.script("config.py", "permissions", "--apply")
            out = json.loads(repo.script("rehearse.py", "--json", check=False).stdout)
            return {r["purpose"]: r["stops"][0]["decision"] for r in out["stopping"]}
        finally:
            repo.close()

    def test_our_own_rules_let_every_form_through(self):
        self.assertEqual(self.rehearse(), {})

    def test_a_rule_that_asks_or_denies_wins_over_ours(self):
        self.assertEqual(self.rehearse(project={"ask": ["Bash(git push:*)"], "deny": ["Bash(gh pr create:*)"]}),
                         {"push the task branch": "ask", "push after a rebase": "ask", "open a draft pull request": "deny"})
        self.assertEqual(self.rehearse(project={"ask": ["Bash(npm test)"]}), {"verify: t": "ask"})

    def test_a_form_without_a_rule_is_named_only_where_ours_are_used(self):
        self.assertEqual(self.rehearse(apply=False), {})
        ours = {"allow": ["Bash(sh /elsewhere/scripts/run *)", "Bash(git *)", "Bash(gh *)"]}
        self.assertEqual(set(self.rehearse(local=ours, apply=False)),
                         {"start a task", "wait for the checks", "record a decision", "finish the task", "verify: t"})
        self.assertEqual(self.rehearse(local=dict(ours, defaultMode="auto"), apply=False), {})


if __name__ == "__main__":
    unittest.main()
