"""What the scan reads about the repository itself: its address, base branch, branch names, who can see it."""

import json
import unittest

from helpers import CONVENTIONAL, Repo

import config
import scan


class AddressTest(unittest.TestCase):
    def test_every_way_to_write_a_github_address(self):
        repo = Repo(CONVENTIONAL)
        try:
            for url in ("https://github.com/o/r", "https://github.com/o/r.git", "https://github.com/o/r/", "https://x@github.com/o/r",
                        "git@github.com:o/r.git", "git@github.com-work:o/r.git", "ssh://git@github.com/o/r.git",
                        "ssh://git@github.com:22/o/r.git", "ssh://git@ssh.github.com:443/o/r.git"):
                repo.git("remote", "set-url", "origin", url)
                self.assertEqual(scan.remote_info(repo.root)[1:], ("github.com", "o/r"), url)
            for url in ("https://notgithub.com/o/r", "https://example.com/github.com/r", "/srv/git/r.git"):
                repo.git("remote", "set-url", "origin", url)
                self.assertEqual(scan.remote_info(repo.root)[1:], ("other", ""), url)
        finally:
            repo.close()


class WhoCanSeeItTest(unittest.TestCase):
    def test_records_go_into_the_pull_request_only_where_the_world_cannot_read_them(self):
        for visibility, commits in (("PRIVATE", True), ("INTERNAL", True), ("PUBLIC", False), (None, False)):
            self.assertIs(config.defaults({"repo": {"visibility": visibility}})["commit_artifacts"], commits, visibility)


class BaseBranchTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.git("push", "-q", "origin", "main:develop")

    def tearDown(self):
        self.repo.close()

    def base(self, rules="", merged=None, view=None):
        return scan.default_branch(self.repo.root, view, rules, merged)["value"]

    def test_the_rules_name_it_only_for_a_pull_request(self):
        self.assertEqual(self.base("Run `gh pr create --draft --base develop --title x`."), "develop")
        self.assertEqual(self.base("gh pr create \\\n  --base=origin/develop."), "develop")
        for text in ("Run `npx nx affected -t test --base=origin/develop`.", "Build with `vite build --base develop`.",
                     "`gh pr create` opens it. `vite build --base develop` builds it."):
            self.assertEqual(self.base(text), "main", text)

    def test_a_branch_that_is_not_on_origin_is_no_base(self):
        self.assertEqual(self.base("gh pr create --base gone"), "main")
        self.assertEqual(self.base(merged=["gone", "gone"]), "main")
        self.assertEqual(self.base(merged=["develop", "develop", "main"]), "develop")

    def test_a_default_that_was_deleted_since_the_clone_is_not_trusted(self):
        self.repo.git("symbolic-ref", "HEAD", "refs/heads/develop", cwd=self.repo.origin)
        self.repo.git("push", "-q", "origin", ":main")
        self.repo.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.assertEqual(self.base(), "develop")

    def test_offline_the_clone_itself_is_asked(self):
        self.repo.git("remote", "set-url", "origin", str(self.repo.root) + "-gone")
        self.assertEqual(self.base(), "main")


class BranchNamesTest(unittest.TestCase):
    def templates(self, *branches):
        repo = Repo(CONVENTIONAL)
        try:
            repo.git("push", "-q", "origin", *["main:refs/heads/" + name for name in branches])
            profile = config.defaults(repo.scan())
            return profile["branch_template"], profile["fix_branch_template"]
        finally:
            repo.close()

    def test_branches_of_bots_and_fixes_are_no_pattern(self):
        for prefix in ("dependabot/npm_and_yarn/", "renovate/", "copilot/", "claude/", "gh-readonly-queue/main/", "revert-1-x/",
                       "fix/", "hotfix/", "release/"):
            many = [prefix + str(n) for n in range(4)]
            self.assertEqual(self.templates("feature/one", *many)[0], "feature/autopilot-{slug}", prefix)

    def test_a_branch_in_the_way_of_the_names_gives_others(self):
        ours = ("autopilot/{slug}", "autopilot/fix-{id}")
        self.assertEqual(self.templates("dev"), ours, "git makes no dev/... beside a branch named dev")
        self.assertEqual(self.templates("developer", "dev-old"), ("dev/{user}/autopilot-{slug}", "dev/{user}/autopilot-fix-{id}"))

    def test_the_base_branch_in_the_way_is_refused(self):
        repo = Repo(CONVENTIONAL)
        try:
            profile = config.defaults(repo.scan())
            for change in ({"base_branch": "dev"}, {"base_branch": "feature", "fix_branch_template": "feature/{id}"}):
                out = repo.script("config.py", "write", stdin=json.dumps(dict(profile, **change)), check=False)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("autopilot/{slug}", out.stderr)
        finally:
            repo.close()


class MergeMethodTest(unittest.TestCase):
    def test_a_pull_with_rebase_is_no_merge_method(self):
        for rules, method in (("Update with `git pull --rebase`. We squash.", "squash"),
                              ("After a merge run git pull --rebase.", "squash"), ("gh pr merge 1 --rebase", "rebase"),
                              ("We use rebase merges.", "rebase"), ("Merge with rebase.", "rebase")):
            self.assertEqual(scan.merge_method(None, rules)["value"], method, rules)


if __name__ == "__main__":
    unittest.main()
