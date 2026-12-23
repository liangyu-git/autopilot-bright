"""A run is found, taken up, started and finished without a person helping."""

import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import CONVENTIONAL, ROOT, Repo  # noqa: E402


class RunTestCase(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile(commit_artifacts=True)

    def tearDown(self):
        self.repo.close()

    def t(self, *args, **kwargs):
        return self.repo.script("tickets.py", *args, **kwargs).stdout.strip()

    def start(self, *args):
        return json.loads(self.repo.script("task.py", "start", *args).stdout)

    def refused(self, name, *args, **kwargs):
        p = self.repo.script(name, *args, check=False, **kwargs)
        self.assertNotEqual(p.returncode, 0, p.stdout)
        return p.stderr

    def run_on(self, slug, *args):
        """A task with its run, one commit and a push, the way the skills start one."""
        started = self.start(slug, *args)
        path = Path(started["path"])
        self.t("new", "--slug", slug, "--mode", "quick", "--request", "x", "--branch", started["branch"], cwd=path)
        (path / (slug + ".txt")).write_text(slug)
        self.repo.git("add", "-A", cwd=path)
        self.repo.git("commit", "-q", "-m", "feat: " + slug, cwd=path)
        self.repo.git("push", "-q", "origin", "HEAD:" + started["branch"], cwd=path)
        return path, started["branch"]

    def merge(self, branch, how):
        """Merge a pushed branch on the remote the way GitHub's three buttons do."""
        git = self.repo.git
        git("fetch", "-q", "origin")
        git("reset", "-q", "--hard", "origin/main")
        git("commit", "-q", "--allow-empty", "-m", "chore: meanwhile")
        if how == "merge":
            git("merge", "-q", "--no-ff", "-m", "Merge", "origin/" + branch)
        elif how == "squash":
            git("merge", "-q", "--squash", "origin/" + branch)
            git("commit", "-q", "-m", "feat: squashed")
        else:
            git("cherry-pick", "origin/main..origin/" + branch)
        git("push", "-q", "origin", "main")
        git("push", "-q", "origin", ":" + branch)

    def fake_gh(self, branch, prs):
        """gh that knows the merged pull requests of one branch."""
        folder = Path(self.repo.tmp.name) / "bin"
        folder.mkdir(exist_ok=True)
        (folder / "prs.json").write_text(json.dumps(prs))
        (folder / "gh").write_text('#!/bin/sh\n[ "$1 $2" = "pr list" ] || exit 1\n'
                                  '[ "$4" = "%s" ] && exec cat "%s/prs.json"\necho "[]"\n' % (branch, folder))
        (folder / "gh").chmod(0o755)
        self.repo.env["PATH"] = "%s%s%s" % (folder, os.pathsep, self.repo.env["PATH"])

    def grow(self, path, name):
        (path / name).write_text(name)
        self.repo.git("add", "-A", cwd=path)
        self.repo.git("commit", "-q", "-m", "feat: " + name, cwd=path)


class WhichRunTest(RunTestCase):
    def test_the_run_of_the_branch_is_meant_however_many_were_merged(self):
        for slug in ("one", "two"):
            path, branch = self.run_on(slug)
            self.repo.script("task.py", "finish", slug)
            self.merge(branch, "rebase")
        path = Path(self.start("three")["path"])
        self.assertIn("name the run with --run", self.refused("tickets.py", "show", cwd=path))
        self.t("new", "--slug", "three", "--mode", "quick", "--request", "x", cwd=path)
        self.assertEqual(json.loads(self.t("show", cwd=path))["slug"], "three")
        self.t("stage", "build", "--next", "x", cwd=path)
        tasks = json.loads(self.repo.script("status.py", "--json").stdout)["tasks"]
        self.assertEqual([[r["slug"] for r in t["runs"]] for t in tasks], [["three"]])
        self.assertEqual([t["slug"] for t in json.loads(self.repo.script("task.py", "list").stdout)], ["three"])

    def test_of_two_runs_on_one_branch_the_open_one_is_meant(self):
        self.t("new", "--slug", "b", "--mode", "quick", "--request", "x")
        self.t("stage", "done")
        self.t("new", "--slug", "a", "--mode", "quick", "--request", "x")
        self.assertEqual(json.loads(self.t("show"))["slug"], "a")
        self.t("stage", "done")
        self.assertEqual(json.loads(self.t("show"))["slug"], "a")


    def test_a_run_merged_on_the_same_branch_is_not_taken_for_the_open_one(self):
        for slug in ("open", "merged"):
            self.t("new", "--slug", slug, "--mode", "quick", "--request", "x")
        # Merged records say `pr`, for nothing is committed after CI; only the open run has a marker.
        self.t("stage", "--run", "merged", "pr", "--next", "x")
        (self.repo.root / ".git/autopilot/active/merged.json").unlink()
        record = self.repo.root / ".autopilot/runs/merged/run.json"
        record.write_text(json.dumps(dict(json.loads(record.read_text()), updated_at="2999-01-01T00:00:00+00:00")))
        self.assertEqual(json.loads(self.t("show"))["slug"], "open")
        self.t("stage", "--run", "open", "done")
        self.assertEqual(json.loads(self.t("show"))["slug"], "merged", "none is open: the last one")

    def test_a_rebase_that_stopped_still_knows_its_run(self):
        path, branch = self.run_on("login")
        git = self.repo.git
        git("checkout", "-q", "--detach", cwd=path)
        self.assertEqual(json.loads(self.t("show", cwd=path))["slug"], "login")
        git("checkout", "-q", branch, cwd=path)
        git("checkout", "-q", "-b", "other", cwd=path)
        self.t("new", "--slug", "other", "--mode", "quick", "--request", "x", cwd=path)
        git("checkout", "-q", branch, cwd=path)
        (self.repo.root / "login.txt").write_text("other")
        git("add", "-A")
        git("commit", "-q", "-m", "feat: other")
        with self.assertRaises(subprocess.CalledProcessError):
            git("rebase", "-q", "main", cwd=path)
        self.assertEqual(json.loads(self.t("show", cwd=path))["slug"], "login")
        tasks = json.loads(self.repo.script("status.py", "--json").stdout)["tasks"]
        self.assertEqual([[r["slug"] for r in t["runs"]] for t in tasks], [["login"]])
        self.assertTrue(self.start("login")["resumed"])


class SessionTestCase(RunTestCase):
    def marker(self, slug="login"):
        return json.loads((self.repo.root / ".git/autopilot/active" / (slug + ".json")).read_text())

    def flights(self):
        return sorted(f.stem for f in (self.repo.root / ".git/autopilot/flights").glob("*.json"))

    def hook(self, name, session):
        event = {"session_id": session, "cwd": str(self.repo.root)}
        return self.repo.script("hooks.py", name, stdin=json.dumps(event)).stdout.strip()


class WhichSessionTest(SessionTestCase):
    def test_a_run_follows_the_session_that_works_on_it(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        path = Path(self.start("login")["path"])
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "x", cwd=path)
        works = [lambda: self.start("login"),
                 lambda: self.t("stage", "build", "--next", "x", cwd=path),
                 lambda: self.t("decide", "--by", "pm", "--text", "x", cwd=path),
                 lambda: self.t("add", "epic", "--title", "x", cwd=path),
                 lambda: self.t("mark", "E01", "ready", cwd=path)]
        for n, work in enumerate(works, 2):
            session = "s-%d" % n
            self.repo.env["CLAUDE_CODE_SESSION_ID"] = session
            self.t("show", cwd=path)
            self.assertEqual(self.marker()["session"], "s-%d" % (n - 1), "looking takes nothing over")
            work()
            self.assertEqual(self.marker()["session"], session)
            self.assertEqual(self.flights(), [session], "the strip moves with the run")
            self.assertIn("block", self.hook("stop", session))
            self.assertEqual(self.hook("stop", "s-%d" % (n - 1)), "")

    def test_a_strip_that_already_flies_keeps_its_own_flight(self):
        for session, slug in (("s-1", "one"), ("s-2", "two")):
            self.repo.env["CLAUDE_CODE_SESSION_ID"] = session
            self.t("new", "--slug", slug, "--mode", "quick", "--request", "x")
        self.t("stage", "--run", "one", "build", "--next", "x")
        self.assertEqual(self.flights(), ["s-2"])
        flight = json.loads((self.repo.root / ".git/autopilot/flights/s-2.json").read_text())
        self.assertEqual(sorted(flight["runs"]), ["one", "two"])

    def flight(self, session):
        return json.loads((self.repo.root / ".git/autopilot/flights" / (session + ".json")).read_text())

    def test_a_run_that_another_session_ends_leaves_no_strip_behind(self):
        for end in ("done", "stopped"):
            self.repo.env["CLAUDE_CODE_SESSION_ID"] = "old-" + end
            self.t("new", "--slug", end, "--mode", "quick", "--request", "x")
            self.repo.env["CLAUDE_CODE_SESSION_ID"] = "new-" + end
            self.t("stage", "--run", end, end)
            self.assertNotIn("old-" + end, self.flights())
            self.assertEqual(self.flight("new-" + end)["view"]["phase"], {"done": "landed"}.get(end, end))

    def test_a_session_that_still_flies_keeps_its_route(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("route", "--stop", "fix-1=One", "--stop", "fix-2=Two", "--stop", "fix-3=Three")
        for slug in ("fix-1", "fix-2"):
            self.t("new", "--slug", slug, "--mode", "fix", "--request", "x")
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-2"
        self.t("decide", "--run", "fix-2", "--by", "qa", "--text", "x")
        self.assertEqual(list(self.flight("s-1")["runs"]), ["fix-1"])
        self.assertEqual([s["name"] for s in self.flight("s-1")["view"]["stops"]], ["One", "Three"])
        self.assertEqual((list(self.flight("s-2")["runs"]), self.flight("s-2")["route"]), (["fix-2"], []))

    def test_a_refused_start_takes_nothing_over(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "x")
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-2"
        self.repo.git("remote", "set-url", "origin", "/nowhere")
        self.refused("task.py", "start", "login")
        self.assertEqual((self.marker()["session"], self.flights()), ("s-1", ["s-1"]))

    def test_a_resumed_session_is_told_where_its_run_is(self):
        entry = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["SessionStart"][-1]
        self.assertEqual(entry["matcher"].split("|"), ["compact", "resume", "fork"])
        name = entry["hooks"][0]["command"].split()[-1]
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "x")
        self.assertIn("autopilot run `login`", self.hook(name, "s-1"))
        self.assertEqual(self.hook(name, "s-2"), "")


class AllowedTest(SessionTestCase):
    """The user's yes: kept with the run, and the run goes on."""

    def setUp(self):
        super().setUp()
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "x")

    def test_a_yes_is_kept_where_a_compaction_cannot_lose_it(self):
        self.assertNotIn("allowed", self.hook("stop", "s-1"))
        self.t("allow", "--stdin", stdin="text: paid image calls\nlimit: 3 images\n")
        self.t("allow", "--text", "deploy to staging")
        for hook in ("stop", "where"):
            self.assertIn("has allowed in this run: paid image calls (limit: 3 images); deploy to staging.", self.hook(hook, "s-1"))
        self.assertEqual([a["text"] for a in json.loads(self.t("show"))["allowed"]], ["paid image calls (limit: 3 images)", "deploy to staging"])
        self.assertIn("| D-1 | User | Allowed: paid image calls (limit: 3 images) |",
                      (self.repo.root / ".autopilot/runs/login/decisions.md").read_text())
        self.t("stage", "build", "--next", "x")
        self.assertEqual(len(self.marker()["allowed"]), 2)

    def test_a_yes_after_the_end_leads_back_into_the_run(self):
        self.assertIn("task.py start login", self.t("stage", "stopped", "--note", "needs a paid call"))
        self.assertIn("task.py start login", self.refused("tickets.py", "allow", "--text", "a paid call"))


class SlugTest(RunTestCase):
    def test_any_bug_id_gives_one_slug_and_a_branch_that_keeps_the_id(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        for ident, slug, branch in (("EBUG-12", "fix-ebug-12", "dev/ana/autopilot-fix-EBUG-12"),
                                    ("BUG: 7", "fix-bug-7", "dev/ana/autopilot-fix-BUG-7")):
            given = "fix-" + ident
            self.t("route", "--stop", given + "=Total", "--stop", "fix-1=Crash")
            started = self.start(given, "--kind", "fix", "--id", ident)
            path = Path(started["path"])
            self.assertEqual((path.name, started["branch"]), (slug, branch))
            run = self.t("new", "--slug", given, "--mode", "fix", "--request", "x", "--branch", branch, cwd=path)
            self.assertEqual(Path(run).name, slug)
            self.t("stage", "--run", given, "fix", "--next", "x", cwd=path)
            view = json.loads((self.repo.root / ".git/autopilot/flights/s-1.json").read_text())["view"]
            self.assertEqual([s["state"] for s in view["stops"]], ["now", "ahead"])
            self.assertEqual(self.repo.script("task.py", "path", given).stdout.strip(), str(path))
            self.repo.script("task.py", "finish", given, "--force")
            self.assertFalse(path.exists())

    def test_a_slug_of_nothing_is_refused(self):
        self.assertIn("slug", self.refused("task.py", "start", "…"))

    def test_names_that_lose_letters_stay_apart(self):
        names = ["fix-登入", "fix-登出", "登入-1", "fix-1", "fix", "登入", "café", "cafe"]
        paths = [self.repo.script("task.py", "path", name).stdout.strip() for name in names]
        self.assertEqual(len(set(paths)), len(names), paths)
        self.assertEqual(self.repo.script("task.py", "path", Path(paths[0]).name).stdout.strip(), paths[0])
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("route", "--stop", "fix-登入=In", "--stop", "fix-登出=Out")
        for name, folder in list(zip(names, paths))[:2]:
            started = self.start(name, "--kind", "fix", "--id", name[4:])
            self.assertEqual((started["path"], started["branch"]), (folder, "dev/ana/autopilot-" + name))
            run = self.t("new", "--slug", name, "--mode", "fix", "--request", "x", cwd=Path(folder))
            self.assertEqual(Path(run).name, Path(folder).name)
        view = json.loads((self.repo.root / ".git/autopilot/flights/s-1.json").read_text())["view"]
        self.assertEqual(len(view["stops"]), 2)

    def test_a_folder_of_another_task_is_not_resumed(self):
        self.start("fix-EBUG 1", "--kind", "fix", "--id", "EBUG 1")
        said = self.refused("task.py", "start", "fix-ebug-1", "--kind", "fix", "--id", "EBUG-2")
        self.assertIn("--branch dev/ana/autopilot-fix-EBUG-1", said)
        self.assertTrue(self.start("fix-ebug-1", "--branch", "dev/ana/autopilot-fix-EBUG-1")["resumed"])


class MergedTest(RunTestCase):
    def test_a_merged_branch_is_not_resumed_and_a_free_start_is_named(self):
        for how in ("merge", "rebase", "squash"):
            path, branch = self.run_on(how)
            sha = self.repo.git("rev-parse", "HEAD", cwd=path)
            if how == "squash":  # its commits are gone from the base: only GitHub knows
                self.repo.git("commit", "-q", "--allow-empty", "-m", "feat: more", cwd=path)
                (path / "more.txt").write_text("x")
                self.repo.git("add", "-A", cwd=path)
                self.repo.git("commit", "-q", "-m", "feat: more", cwd=path)
                self.repo.git("push", "-q", "origin", "HEAD:" + branch, cwd=path)
                sha = self.repo.git("rev-parse", "HEAD", cwd=path)
                self.fake_gh(branch, [{"number": 9, "headRefOid": sha}])
            self.merge(branch, how)
            with self.subTest(how, worktree=True):
                said = self.refused("task.py", "start", how)
                self.assertIn("task.py finish " + how, said)
                self.assertIn("task.py start %s-2" % how, said)
            self.repo.script("task.py", "finish", how)
            with self.subTest(how, worktree=False):
                self.assertIn("task.py start %s-2" % how, self.refused("task.py", "start", how))
            self.assertFalse(self.start(how + "-2")["resumed"])

    def test_a_merged_fix_names_a_free_id_and_a_deleted_branch_changes_nothing(self):
        path, branch = self.run_on("fix-12", "--kind", "fix", "--id", "12")
        self.repo.script("task.py", "finish", "fix-12", "--delete-branch")
        self.merge(branch, "rebase")
        said = self.refused("task.py", "start", "fix-12", "--kind", "fix", "--id", "12")
        self.assertIn("task.py start fix-12-2 --kind fix --id 12-2", said)
        self.assertFalse(self.start("fix-12-2", "--kind", "fix", "--id", "12-2")["resumed"])

    def test_a_merged_run_whose_records_stay_on_the_machine_and_whose_branch_is_gone(self):
        self.repo.setup_profile(commit_artifacts=False)
        path, branch = self.run_on("login")
        self.repo.script("task.py", "finish", "login")
        self.repo.git("branch", "-D", branch)
        kept = self.repo.root / ".git/autopilot/runs"
        (kept / "login-2").mkdir()
        self.repo.git("push", "-q", "origin", ":" + branch)
        self.assertIn("task.py start login-3", self.refused("task.py", "start", "login"))
        shutil.rmtree(str(kept / "login"))
        self.fake_gh(branch, [{"number": 9, "headRefOid": "0" * 40}])
        self.assertIn("#9", self.refused("task.py", "start", "login"))

    def test_open_new_and_reused_branches_resume(self):
        self.start("empty")
        self.repo.script("task.py", "finish", "empty")
        self.assertTrue(self.start("empty")["resumed"])
        path, branch = self.run_on("again")
        self.fake_gh(branch, [{"number": 9, "headRefOid": "0" * 40}])
        self.merge(branch, "rebase")
        (path / "later.txt").write_text("x")
        self.repo.git("add", "-A", cwd=path)
        self.repo.git("commit", "-q", "-m", "feat: later", cwd=path)
        self.assertTrue(self.start("again")["resumed"])


class SquashTest(RunTestCase):
    def test_a_pull_request_that_went_on_elsewhere_counts(self):
        path, branch = self.run_on("login")
        self.grow(path, "two")
        mine = self.repo.git("rev-parse", "HEAD", cwd=path)
        self.grow(path, "three")
        theirs = self.repo.git("rev-parse", "HEAD", cwd=path)
        self.repo.git("push", "-q", "origin", "HEAD:" + branch, "HEAD:refs/pull/9/head", cwd=path)
        self.merge(branch, "squash")
        self.repo.git("reset", "-q", "--hard", mine, cwd=path)
        # The last commits were made on another machine: this clone has never seen them.
        self.repo.git("reflog", "expire", "--expire=now", "--all", cwd=path)
        self.repo.git("fetch", "-q", "--prune", "origin")
        self.repo.git("prune", "--expire=now")
        self.assertNotEqual(subprocess.run(["git", "cat-file", "-e", theirs], cwd=str(self.repo.root),
                                           stderr=subprocess.DEVNULL).returncode, 0)
        self.fake_gh(branch, [{"number": 9, "headRefOid": theirs}])
        self.assertIn("#9", self.refused("task.py", "start", "login"))

    def test_a_squash_is_seen_without_github_and_later_work_is_not_lost(self):
        path, branch = self.run_on("login")
        self.grow(path, "two")
        (path / ".autopilot/runs/login/decisions.md").write_text("later")
        self.repo.git("commit", "-q", "-am", "docs: record", cwd=path)
        self.repo.git("push", "-q", "origin", "HEAD:" + branch, cwd=path)
        self.merge(branch, "squash")
        self.assertIn("task.py finish login", self.refused("task.py", "start", "login"))
        self.grow(path, "after")
        self.assertTrue(self.start("login")["resumed"])
        self.assertIn("unpushed", self.refused("task.py", "finish", "login"))
        self.repo.git("reset", "-q", "--hard", "HEAD~1", cwd=path)
        self.repo.script("task.py", "finish", "login")
        self.assertIn("task.py start login-2", self.refused("task.py", "start", "login"))

    def test_a_squash_with_a_solved_conflict_is_known_by_its_records(self):
        path, branch = self.run_on("login")
        git = self.repo.git
        self.grow(path, "two")
        (path / ".autopilot/runs/login/decisions.md").write_text("last")
        git("commit", "-q", "-am", "docs: record", cwd=path)
        git("push", "-q", "origin", "HEAD:" + branch, cwd=path)
        git("fetch", "-q", "origin")
        git("merge", "-q", "--squash", "origin/" + branch)
        (self.repo.root / "two").write_text("solved another way")
        git("add", "-A")
        git("commit", "-q", "-m", "feat: squashed")
        git("push", "-q", "origin", "main")
        self.assertIn("login-2", self.refused("task.py", "start", "login"))
        self.grow(path, "after")
        self.assertTrue(self.start("login")["resumed"])


class FinishTest(RunTestCase):
    def test_a_run_ends_with_its_folder(self):
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.t("route", "--stop", "one=One", "--stop", "two=Two")
        for slug in ("one", "two"):
            path = Path(self.start(slug)["path"])
            self.t("new", "--slug", slug, "--mode", "fix", "--request", "x", cwd=path)
        strip = self.repo.root / ".git/autopilot/flights/s-1.json"
        event = json.dumps({"session_id": "s-1", "cwd": str(self.repo.root)})
        self.repo.script("task.py", "finish", "one", "--force")
        self.assertEqual(list(json.loads(strip.read_text())["runs"]), ["two"])
        self.assertIn("`two`", self.repo.script("hooks.py", "stop", stdin=event).stdout)
        self.repo.script("task.py", "finish", "two", "--force")
        self.assertEqual(self.repo.script("hooks.py", "stop", stdin=event).stdout, "")
        self.assertFalse(strip.exists())

    def test_a_shell_that_stands_in_the_folder_is_told_where_to_go(self):
        started = self.start("login")
        path = Path(started["path"])
        self.assertEqual(Path(started["checkout"]).resolve(), self.repo.root.resolve())
        (path / "deep").mkdir()
        said = self.repo.script("task.py", "finish", "login", cwd=path / "deep").stdout
        self.assertEqual([str(f.relative_to(path)) for f in path.rglob("*")], ["deep"], "a shell can still say where it is")
        self.assertIn("cd %s" % self.repo.root.resolve(), said)
        self.assertNotIn(str(path), self.repo.git("worktree", "list"))
        self.repo.script("hooks.py", "stop", stdin=json.dumps({"session_id": "s-9", "cwd": str(self.repo.root)}))
        self.assertFalse(path.exists(), "gone when the turn ends")
        self.assertTrue(Path(self.start("login")["path"]).is_dir(), "and the task can be taken up again")

    def test_an_open_pull_request_that_would_conflict_is_named(self):
        gh = Path(self.repo.tmp.name) / "bin/gh"
        gh.parent.mkdir(exist_ok=True)
        heads = []
        for name in ("login", "logout"):
            path = Path(self.start(name)["path"])
            (path / "same.txt").write_text(name)
            self.repo.git("add", "-A", cwd=path)
            self.repo.git("commit", "-qm", "feat: x", cwd=path)
            heads.append(self.repo.git("branch", "--show-current", cwd=path))
            self.repo.git("push", "-q", "-u", "origin", "HEAD:" + heads[-1], cwd=path)
        gh.write_text("#!/bin/sh\necho '%s'\n" % json.dumps([{"headRefName": h, "number": n + 1} for n, h in enumerate(heads)]))
        gh.chmod(0o755)
        self.repo.env["PATH"] = "%s:%s" % (gh.parent, self.repo.env["PATH"])
        version = tuple(int(x) for x in re.findall(r"\d+", self.repo.git("--version"))[:2])
        if version >= (2, 38):
            self.assertIn("conflicts with #1", self.repo.script("task.py", "finish", "logout").stdout)

    def test_work_that_git_cannot_see_is_not_thrown_away(self):
        path = Path(self.start("login")["path"])
        (path / "new.txt").write_text("work")
        index = Path(self.repo.git("rev-parse", "--absolute-git-dir", cwd=path)) / "index"
        index.write_bytes(b"broken")
        said = self.refused("task.py", "finish", "login")
        self.assertIn("nothing was removed", said)
        self.assertTrue((path / "new.txt").exists())
        listed = json.loads(self.repo.script("task.py", "list").stdout)
        self.assertEqual([(t["slug"], t["dirty"]) for t in listed], [("login", None)])
        self.repo.script("task.py", "finish", "login", "--force")
        self.assertFalse(path.exists())


class RebaseTest(RunTestCase):
    def base_moves(self, name, text, branch="main"):
        """A commit on the base, pushed from another machine."""
        there = Path(self.repo.tmp.name) / ("mate-" + name)
        self.repo.git("clone", "-q", "-b", branch, str(self.repo.origin), str(there))
        (there / name).write_text(text)
        self.repo.git("add", "-A", cwd=there)
        self.repo.git("commit", "-q", "-m", "feat: meanwhile", cwd=there)
        self.repo.git("push", "-q", "origin", "HEAD:" + branch, cwd=there)

    def rebase(self, path, check=True):
        return self.repo.script("task.py", "rebase", cwd=path, check=check)

    def test_a_task_moves_onto_the_base_its_run_has(self):
        self.repo.git("push", "-q", "origin", "main:release")
        started = self.start("login", "--base", "release")
        path = Path(started["path"])
        self.t("new", "--slug", "login", "--mode", "fix", "--request", "x", "--branch", started["branch"], "--base", "release", cwd=path)
        self.grow(path, "a")
        self.base_moves("main.txt", "x")
        self.base_moves("release.txt", "x", "release")
        self.assertIn("origin/release", self.rebase(path).stdout)
        self.assertEqual(((path / "release.txt").exists(), (path / "main.txt").exists(), (path / "a").exists()), (True, False, True))

    def test_a_conflict_is_told_and_goes_on_with_the_same_command(self):
        path, branch = self.run_on("login")
        self.base_moves("login.txt", "theirs")
        out = self.rebase(path, check=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn("login.txt", out.stderr)
        self.assertIn("login.txt", self.repo.git("diff", "--name-only", "--diff-filter=U", cwd=path))
        self.assertIn("login.txt", self.rebase(path, check=False).stderr, "still not solved")
        (path / "login.txt").write_text("both")
        self.repo.git("add", "login.txt", cwd=path)
        self.repo.env["TERM"] = "dumb"
        self.rebase(path)
        self.assertEqual(self.repo.git("branch", "--show-current", cwd=path), branch)
        self.assertEqual((path / "login.txt").read_text(), "both")
        self.assertIn("feat: meanwhile", self.repo.git("log", "--format=%s", cwd=path))

    def test_what_is_not_committed_is_in_the_way_and_stays(self):
        path, _ = self.run_on("login")
        self.base_moves("b.txt", "x")
        (path / "login.txt").write_text("more")
        out = self.rebase(path, check=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn("commit", out.stderr)
        self.assertEqual((path / "login.txt").read_text(), "more")

    def test_the_users_own_checkout_is_left_alone(self):
        self.start("login")
        self.assertIn("task", self.rebase(self.repo.root, check=False).stderr)


class NamesThatEndTheSameTest(RunTestCase):
    def test_a_branch_whose_name_only_ends_the_same_is_another_one(self):
        self.repo.setup_profile(branch_template="autopilot-{slug}")
        self.repo.git("checkout", "-q", "-b", "mine")
        self.grow(self.repo.root, "mine")
        self.repo.git("push", "-q", "origin", "HEAD:refs/heads/team/autopilot-login")
        started = self.start("login")
        self.assertEqual((started["branch"], started["resumed"]), ("autopilot-login", False))
        self.repo.git("push", "-q", "origin", "HEAD:refs/heads/team/develop")
        self.repo.setup_profile(base_branch="develop")
        doctor = {r["check"]: r["state"] for r in json.loads(self.repo.script("doctor.py", "--json").stdout)}
        self.assertEqual(doctor["origin"], "fail")


if __name__ == "__main__":
    unittest.main()
