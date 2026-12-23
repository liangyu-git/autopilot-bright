"""What happens to a run between its start and its end: other machines, other sessions, cut off half-way."""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import ROOT, SCRIPTS  # noqa: E402
from test_runs import RunTestCase  # noqa: E402


class LifeTestCase(RunTestCase):
    def setUp(self):
        super().setUp()
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.state = self.repo.root / ".git/autopilot"

    def marker(self, slug="login"):
        return json.loads((self.state / "active" / (slug + ".json")).read_text())

    def hook(self, name="stop", session="s-1", **extra):
        event = dict({"session_id": session, "cwd": str(self.repo.root)}, **extra)
        return self.repo.script("hooks.py", name, stdin=json.dumps(event)).stdout.strip()

    def new(self, slug="login", mode="quick", *start):
        started = self.start(slug, *start)
        path = Path(started["path"])
        self.t("new", "--slug", slug, "--mode", mode, "--request", "x", "--branch", started["branch"], cwd=path)
        return path, started["branch"]

    def push(self, path, branch):
        self.repo.git("push", "-q", "origin", "HEAD:" + branch, cwd=path)

    def set(self, *changes):
        args = [x for c in changes for x in ("--set", c)]
        self.repo.script("config.py", "write", "--from", "profile", *args)

    def mate(self, branch, name="mate.txt"):
        """A commit pushed to the branch from another machine."""
        there = Path(self.repo.tmp.name) / "mate"
        if not there.exists():
            self.repo.git("clone", "-q", str(self.repo.origin), str(there))
        self.repo.git("fetch", "-q", "origin", cwd=there)
        self.repo.git("checkout", "-q", "-B", branch, "origin/" + branch, cwd=there)
        self.grow(there, name)
        self.repo.git("push", "-q", "origin", branch, cwd=there)


class NewTest(LifeTestCase):
    def test_a_run_is_made_only_on_its_own_branch(self):
        started = self.start("login")
        args = ("new", "--slug", "login", "--mode", "fix", "--request", "x", "--branch", started["branch"])
        said = self.refused("tickets.py", *args)
        self.assertIn(started["branch"], said)
        self.assertFalse((self.repo.root / ".autopilot").exists())
        self.t(*args, cwd=started["path"])

    def test_a_second_new_says_the_run_is_there(self):
        path, branch = self.new()
        said = self.refused("tickets.py", "new", "--slug", "login", "--mode", "quick", "--request", "x", cwd=path)
        self.assertIn("tickets.py show", said)

    def test_a_story_waits_only_for_stories(self):
        path, _ = self.new(mode="full")
        self.t("add", "epic", "--title", "a", cwd=path)
        self.t("add", "story", "--epic", "E01", "--title", "a", cwd=path)
        for wrong in ("E01", "E01-S01,E01-S09"):
            said = self.refused("tickets.py", "add", "story", "--epic", "E01", "--title", "b", "--depends", wrong, cwd=path)
            self.assertIn(wrong.split(",")[-1], said)
        for title, depends in (("b", "E01-S01"), ("c", "E01-S01, E01-S02")):
            self.t("add", "story", "--epic", "E01", "--title", title, "--depends", depends, cwd=path)
        for n in "123":
            self.t("mark", "E01-S0" + n, "ready", cwd=path)
        self.assertEqual(self.t("next", cwd=path).split()[0], "E01-S01")
        self.t("mark", "E01-S01", "blocked", cwd=path)
        self.assertEqual(self.t("next", cwd=path).splitlines(),
                         ["none", "E01-S02 waits for E01-S01", "E01-S03 waits for E01-S01, E01-S02"])


class OtherMachineTest(LifeTestCase):
    def test_commits_pushed_by_somebody_else_come_along(self):
        path, branch = self.run_on("login")
        self.mate(branch)
        self.start("login")
        self.assertTrue((path / "mate.txt").exists())
        self.mate(branch, "two.txt")
        self.repo.script("task.py", "finish", "login", "--force")
        self.start("login")
        self.assertTrue((path / "two.txt").exists())

    def test_two_histories_stop_the_start_and_lose_nothing(self):
        path, branch = self.run_on("login")
        self.mate(branch)
        self.grow(path, "mine.txt")
        for folder_is_there in (True, False):
            said = self.refused("task.py", "start", "login")
            self.assertIn("git rebase origin/" + branch, said)
            self.assertIn("feat: mate.txt", said)
            if folder_is_there:
                self.repo.script("task.py", "finish", "login", "--force")
        self.repo.git("rebase", "-q", "origin/" + branch, cwd=path)
        self.start("login")
        self.assertTrue((path / "mate.txt").exists() and (path / "mine.txt").exists())

    def test_our_own_rebase_that_was_not_pushed_goes_on(self):
        path, branch = self.run_on("login")
        self.repo.git("fetch", "-q", "origin")
        self.repo.git("commit", "-q", "--allow-empty", "-m", "chore: base moved")
        self.repo.git("push", "-q", "origin", "main")
        self.repo.git("rebase", "-q", "main", cwd=path)
        head = self.repo.git("rev-parse", "HEAD", cwd=path)
        self.start("login")
        self.assertEqual(self.repo.git("rev-parse", "HEAD", cwd=path), head)
        self.mate(branch)
        self.assertIn("feat: mate.txt", self.refused("task.py", "start", "login"))


class FolderTest(LifeTestCase):
    def test_the_folder_of_another_clone_is_not_taken(self):
        path, _ = self.new()
        other = Path(self.repo.tmp.name) / "other" / "app"
        self.repo.git("clone", "-q", "-b", "main", str(self.repo.origin), str(other))
        shutil.copytree(str(self.state), str(other / ".git/autopilot"),
                        ignore=shutil.ignore_patterns("active", "flights"))
        for args in (("start", "login"), ("finish", "login", "--force")):
            said = self.refused("task.py", *args, cwd=other)
            self.assertIn(str(path), said)
            self.assertIn("worktree_dir", said)
        self.assertTrue(path.exists())
        self.assertTrue(self.marker())

    def test_a_folder_that_is_no_worktree_is_refused_and_an_empty_one_used(self):
        path = Path(self.repo.tmp.name) / "tasks/login"
        path.mkdir(parents=True)
        (path / "leftover.txt").write_text("x")
        said = self.refused("task.py", "start", "login")
        self.assertIn(str(path), said)
        (path / "leftover.txt").unlink()
        self.assertEqual(self.start("login")["resumed"], False)

    def test_a_folder_deleted_by_hand_traps_nobody(self):
        path, branch = self.new()
        self.new("other")
        shutil.rmtree(str(path))
        self.assertIn("task.py finish login", self.hook())
        self.assertEqual([t["slug"] for t in json.loads(self.repo.script("task.py", "list").stdout)], ["other"])
        self.repo.script("status.py")
        self.repo.script("task.py", "finish", "login")
        self.assertNotIn("`login`", self.hook())
        self.assertNotIn(str(path), self.repo.git("worktree", "list"))
        path, _ = self.new("again")
        shutil.rmtree(str(path))
        self.assertTrue(self.start("again")["resumed"])
        self.assertTrue(path.exists())

    def test_records_stay_out_of_git_with_a_shared_profile_too(self):
        profile = json.loads(self.repo.script("config.py", "show").stdout)
        profile.pop("_scopes")
        profile["commit_artifacts"] = False
        there = Path(self.repo.tmp.name) / "mate"
        profile["worktree_dir"] = str(there) + "-tasks"
        self.repo.script("config.py", "write", "--scope", "shared", stdin=json.dumps(profile))
        self.repo.git("add", ".autopilot/profile.json")
        self.repo.git("commit", "-q", "-m", "chore: share the profile")
        self.repo.git("push", "-q", "origin", "main")
        self.repo.git("clone", "-q", "-b", "main", str(self.repo.origin), str(there))
        path = json.loads(self.repo.script("task.py", "start", "login", cwd=there).stdout)["path"]
        self.t("new", "--slug", "login", "--mode", "quick", "--request", "secret", cwd=path)
        self.assertEqual(self.repo.git("status", "--porcelain", cwd=path), "")

    def test_starts_side_by_side_share_a_moving_base(self):
        for round_ in range(3):
            self.mate("main", "base-%d.txt" % round_)
            running = [subprocess.Popen([sys.executable, str(SCRIPTS / "task.py"), "start", "p%d-%d" % (round_, n)],
                                        cwd=str(self.repo.root), env=self.repo.env, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.PIPE, universal_newlines=True) for n in range(5)]
            for p in running:
                said = p.communicate()[1]
                self.assertEqual(p.returncode, 0, said)

    def test_a_setup_cut_short_is_done_again(self):
        source = self.repo.root / ".env"
        source.write_text("A=1\n")
        flag = Path(self.repo.tmp.name) / "fail"
        flag.write_text("")
        self.set('worktree_copy=[".env"]', "worktree_setup=" + json.dumps(["test ! -e %s && echo x >> %s.log" % (flag, flag)]))
        started = self.start("login")
        self.assertFalse(started["setup"][0]["ok"])
        path = Path(started["path"])
        (path / ".env").unlink()
        flag.unlink()
        again = self.start("login")
        self.assertTrue(again["resumed"] and again["setup"][0]["ok"])
        self.assertTrue((path / ".env").exists())
        self.assertEqual(self.start("login")["setup"], [])
        self.assertEqual(Path(str(flag) + ".log").read_text(), "x\n")


OLD_GIT = """#!/bin/sh
if [ "$1" = rev-parse ] && [ "$2" = --path-format=absolute ]; then
  echo "$2"; shift 2; exec "%s" rev-parse "$@"
fi
exec "%s" "$@"
"""


class OldGitTest(LifeTestCase):
    def test_git_without_absolute_paths_puts_nothing_in_the_project(self):
        folder = Path(self.repo.tmp.name) / "bin"
        folder.mkdir()
        real = shutil.which("git")
        (folder / "git").write_text(OLD_GIT % (real, real))
        (folder / "git").chmod(0o755)
        self.repo.env["PATH"] = "%s%s%s" % (folder, os.pathsep, self.repo.env["PATH"])
        path, _ = self.new()
        deep = path / "deep"
        deep.mkdir()
        self.t("stage", "build", "--next", "x", cwd=deep)
        self.assertIn("block", self.hook(cwd=str(deep)))
        self.assertEqual(self.repo.git("status", "--porcelain", "-uall"), "")
        self.assertNotIn("path-format", self.repo.git("status", "--porcelain", "-uall", cwd=path))

    def test_nobody_asks_for_absolute_paths(self):
        for f in [*SCRIPTS.glob("*.py"), ROOT / "hooks/flight/register.tsx"]:
            self.assertNotIn("--path-format", f.read_text(encoding="utf-8"), f.name)


class TakenUpTest(LifeTestCase):
    def test_a_finished_or_stopped_run_goes_on_as_a_change(self):
        for slug, end in (("done", "done"), ("stopped", "stopped")):
            path, branch = self.new(slug, "full")
            self.t("stage", "build", "--next", "Build E01-S02", cwd=path)
            self.grow(path, "a")
            self.push(path, branch)
            self.t("stage", end, "--note", "x", cwd=path)
            for folder_is_there in (True, False):
                if not folder_is_there:
                    self.t("stage", end, "--note", "x", cwd=path)
                    self.repo.script("task.py", "finish", slug)
                started = self.start(slug)
                run = path / ".autopilot/runs" / slug
                self.assertEqual(Path(started["run"]).resolve(), run.resolve())
                state = json.loads(self.t("show", cwd=path))
                self.assertEqual((started["stage"], state["stage"]), ("change", "change"))
                self.assertIn("Build E01-S02", state["next"])
                self.assertEqual(self.marker(slug)["worktree"], self.repo.git("rev-parse", "--show-toplevel", cwd=path))
                self.assertTrue((run / "tmp/.gitignore").exists() and (run / "epics").is_dir() and (run / "stories").is_dir())
                self.t("add", "epic", "--title", "e", cwd=path)
                self.assertIn("block", self.hook())
                flight = json.loads((self.state / "flights/s-1.json").read_text())
                self.assertEqual(flight["view"]["stage"], "change")
                self.grow(path, "after")
                self.push(path, branch)
            self.t("stage", "done", cwd=path)

    def test_records_merged_into_the_branch_as_pr_are_finished_too(self):
        path, branch = self.new()
        self.t("stage", "pr", "--pr", "7", "--next", "CI", cwd=path)
        self.grow(path, "a")
        self.push(path, branch)
        self.t("stage", "done", cwd=path)
        self.repo.script("task.py", "finish", "login")
        self.assertEqual(self.start("login")["stage"], "change")
        self.assertEqual(json.loads(self.t("show", cwd=path))["pr"], 7)

    def test_a_run_with_a_pull_request_is_a_change_whatever_was_committed_last(self):
        path, branch = self.new(mode="full")
        self.t("stage", "pr", "--pr", "7", "--next", "CI", cwd=path)
        self.t("stage", "verify", "--next", "Verify the change", cwd=path)
        self.assertEqual(self.start("login")["stage"], "verify", "open on this machine: it goes on")
        self.grow(path, "a")
        self.push(path, branch)
        (self.state / "active/login.json").unlink()
        started = self.start("login")
        self.assertEqual(started["stage"], "change")
        self.assertEqual(json.loads(self.t("show", cwd=path))["pr"], 7)

    def test_a_run_keeps_the_base_it_was_made_for(self):
        git = self.repo.git
        git("push", "-q", "origin", "main:release", "main:other")
        started = self.start("login", "--base", "release")
        path, branch = Path(started["path"]), started["branch"]
        self.t("new", "--slug", "login", "--mode", "fix", "--request", "x", "--branch", branch, "--base", "release", cwd=path)
        self.assertEqual(self.start("login")["base"], "release")
        self.assertEqual(self.start("login", "--base", "other")["base"], "other")
        self.grow(path, "a")
        self.push(path, branch)
        self.t("stage", "done", cwd=path)
        self.repo.script("task.py", "finish", "login")
        self.assertEqual(self.start("login")["base"], "release", "from the branch")
        self.repo.script("task.py", "finish", "login")
        git("branch", "-q", "-D", branch)
        git("update-ref", "-d", "refs/remotes/origin/" + branch)
        self.assertEqual(self.start("login")["base"], "release", "from the branch on the remote")
        self.assertEqual(self.start("fresh")["base"], "main")

    def test_an_open_run_keeps_its_stage(self):
        self.assertIsNone(self.start("fresh")["run"])
        path, branch = self.new()
        self.t("stage", "build", "--next", "Build it", cwd=path)
        self.assertEqual(self.start("login")["stage"], "build")
        self.grow(path, "a")
        self.push(path, branch)
        (self.state / "active/login.json").unlink()  # as on another machine
        self.assertEqual(self.start("login")["stage"], "build")
        self.assertEqual(self.marker()["next"], "Build it")

    def test_a_bug_that_could_not_be_reproduced_can_be_tried_again(self):
        self.repo.setup_profile(commit_artifacts=False)
        # With --delete-branch as the skill does it, without as an earlier version did.
        for how in ("--delete-branch", None):
            path, branch = self.new("fix-12", "fix", "--kind", "fix", "--id", "12")
            self.t("stage", "stopped", "--note", "could not reproduce", cwd=path)
            if how:
                (path / ".autopilot/runs/fix-12/bug.md").write_text("not slow here: 3 ms")
                said = self.repo.script("task.py", "finish", "fix-12", "--force", how).stdout
                self.assertIn("runs/fix-12", said)
                self.assertEqual((self.state / "runs/fix-12/bug.md").read_text(), "not slow here: 3 ms", "for the next try")
            else:
                self.repo.script("task.py", "finish", "fix-12", "--force")
                self.assertTrue((self.state / "runs/fix-12").exists())
                self.repo.git("branch", "-D", branch)
                started = self.start("fix-12", "--kind", "fix", "--id", "12")
                self.assertEqual((started["path"], started["run"]), (str(path), None))


class StopHookTest(LifeTestCase):
    def test_only_what_the_run_waits_for_lets_the_session_rest(self):
        self.set('verify=[{"name": "t", "cwd": ".", "run": "npm test"}]', 'ci.command="make ci"')
        self.new()
        rest = [{"type": "subagent"}, {"type": "teammate"}, {"type": "workflow"},
                {"type": "shell", "command": "sh /x/run checks.py 7"}, {"type": "monitor", "command": "make ci"},
                {"type": "shell", "command": "cd api && npm test"}]
        for task in rest:
            self.assertEqual(self.hook(background_tasks=[dict(task, id="1")]), "", task)
        serve = {"id": "2", "type": "shell", "command": "npm run dev", "description": "dev server"}
        said = json.loads(self.hook(background_tasks=[serve]))["reason"]
        self.assertIn("npm run dev", said)
        self.assertEqual(self.hook(background_tasks=[serve, dict(rest[0], id="1")]), "")

    def test_a_report_that_came_in_as_the_turn_ends_is_waited_for(self):
        self.new()
        transcript, strip = Path(self.repo.tmp.name) / "t.jsonl", self.state / "flights/s-1.json"

        def rests(*lines):
            """Each line: an operation and how many seconds ago it was."""
            out = ['cut off "queue-operation" }', json.dumps({"type": "user", "message": 'says "queue-operation"'})]
            for operation, ago, *more in lines:
                at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - ago)) + ".975Z"
                out.append(json.dumps(dict({"type": "queue-operation", "operation": operation, "timestamp": at}, **(more or [{}])[0])))
            transcript.write_text("\n".join(out) + "\n", encoding="utf-8")
            is_let_go = self.hook(background_tasks=[], transcript_path=str(transcript)) == ""
            self.assertEqual(json.loads(strip.read_text()).get("resting", False), not is_let_go, "the strip says paused only then")
            return is_let_go

        def report(name, ago, **more):
            """What is noted when a subagent ends: its report, without the text, and the notice."""
            text = "<task-notification>\n<task-id>%s</task-id>\n<status>completed</status>\n<summary>%s</summary>"
            return [("enqueue", ago), ("enqueue", ago, dict({"content": text % (name, 'Agent "Review" finished')}, **more))]

        def says(text):
            return "says", 0, {"type": "user", "message": text}
        a, b = report("a1", 5), report("b2", 5)
        self.assertTrue(rests(*a), "Claude reads it when the turn is over")
        self.assertTrue(rests(*a, *b, ("dequeue", 4), says('from="a1"')), "one is read, and the other waits")
        self.assertFalse(rests(*a, ("dequeue", 4), says('from="a1"')), "read: the notice that is left wakes nobody")
        self.assertTrue(rests(*report("a1", 300), *b), "one that was lost is left out")
        self.assertFalse(rests(*report("a1", 300)), "lost: nothing would wake the session")
        self.assertFalse(rests(*a, ("popAll", 2)))
        # The form of the transcript is nobody's promise: each of the two signs is enough to go on as if nothing waited.
        self.assertFalse(rests(*a, says('from="a1"')), "no word of what is taken out any more")
        self.assertFalse(rests(*a, ("dequeue", 4)), "the conversation names it no more")
        self.assertFalse(rests(*a, ("taken", 4)), "another word for it")
        self.assertFalse(rests(a[0], ("enqueue", 5)), "a notice without its text")
        self.assertFalse(rests(a[1]), "a notice alone")
        self.assertFalse(rests(*report("a1", 5, content='<notice><task-id>a1</task-id><summary>Agent "x"')))
        self.assertFalse(rests(*report("a1", 5, timestamp=None)))
        command = {"content": a[1][2]["content"].replace('Agent "Review"', 'Background command "Wait for CI"')}
        self.assertFalse(rests(("enqueue", 1), ("enqueue", 1, command)), "it does not always wake Claude")
        self.assertFalse(rests(("enqueue", 1, {"content": "and in blue"})), "it is read between two commands")
        self.assertIn("block", self.hook(transcript_path="/none"))

    def test_a_watcher_with_a_name_like_a_check_is_no_check(self):
        self.set('verify=[{"name": "t", "cwd": ".", "run": "npm run test"}, {"name": "l", "cwd": ".", "run": "npm run lint && npm run types"}]',
                 'ci.command="make"')
        self.new()
        strip = self.state / "flights/s-1.json"
        for command, waits in (("npm run test", True), ("npm run test:watch", False), ("make", True), ("make serve", False),
                               ("timeout 600 npm run test > tmp/verify.log 2>&1", True), ("cd api && CI=1 npm run test", True),
                               ("npm run test -- --watch", False), ("npm run lint && npm run types", True), ("npm run lint", False),
                               ("sh '/x y/run' checks.py 7 --minutes 110", True), ("tail -f checks.py", False), ("tail -f 'npm run test'", False)):
            said = self.hook(background_tasks=[{"id": "1", "type": "shell", "command": command}])
            self.assertEqual(said == "", waits, command)
            self.assertEqual(json.loads(strip.read_text()).get("resting", False), not waits, command)

    def test_a_new_next_step_is_progress_and_a_stuck_run_lets_the_others_go_on(self):
        self.set("goal.max_continues=2")
        path, _ = self.new("a")
        for n in range(4):
            self.t("stage", "build", "--next", "Build %d" % n, cwd=path)
            self.assertIn("`a`", self.hook())
        self.new("b")
        self.assertIn("`a`", self.hook())
        self.assertIn("`b`", self.hook())
        self.assertIn("`b`", self.hook())
        self.assertEqual(self.hook(), "")

    def test_the_shared_profile_can_switch_it_off(self):
        self.new()
        profile = json.loads(self.repo.script("config.py", "show").stdout)
        profile.pop("_scopes")
        goal = profile.pop("goal")
        (self.state / "profile.json").write_text(json.dumps(profile))
        self.assertIn("block", self.hook())
        shared = self.repo.root / ".autopilot/profile.json"
        shared.parent.mkdir(exist_ok=True)
        shared.write_text(json.dumps({"goal": dict(goal, enabled=False)}))
        self.assertEqual(self.hook(), "")

    def test_a_fork_is_told_and_takes_nothing(self):
        entry = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["SessionStart"][-1]
        self.assertIn("fork", entry["matcher"].split("|"))
        path, _ = self.new()
        transcript = Path(self.repo.tmp.name) / "fork.jsonl"
        transcript.write_text(json.dumps({"path": self.marker()["worktree"]}) + "\n")
        fork = {"session": "s-2", "source": "fork", "transcript_path": str(transcript)}
        self.assertIn("task.py start login", self.hook("where", **fork))
        self.assertEqual(self.hook(session="s-2", transcript_path=str(transcript)), "")
        self.assertEqual(self.marker()["session"], "s-1")
        transcript.write_text("{}\n")
        self.assertEqual(self.hook("where", **fork), "")
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-2"
        self.start("login")
        self.assertIn("block", self.hook(session="s-2"))


class DamagedTest(LifeTestCase):
    def test_a_damaged_marker_is_made_again(self):
        path, _ = self.new()
        marker = self.state / "active/login.json"
        for text in ("", "{ half", "[]"):
            for work in (lambda: self.t("stage", "build", "--next", "x", cwd=path),
                         lambda: self.t("decide", "--by", "pm", "--text", "x", cwd=path), lambda: self.start("login")):
                marker.write_text(text)
                self.assertEqual(self.hook(), "")
                self.repo.script("status.py")
                work()
                self.assertIn("block", self.hook())
        marker.write_text("")
        self.repo.script("task.py", "finish", "login", "--force")
        self.assertFalse(marker.exists())

    def test_a_damaged_record_is_said_plainly_and_hides_no_other(self):
        path, _ = self.new()
        record = path / ".autopilot/runs/login/run.json"
        for text in ("", "{ half", "[]"):
            record.write_text(text)
            for name, args, cwd in (("tickets.py", ("show", "--run", "login"), path), ("task.py", ("start", "login"), None)):
                said = self.refused(name, *args, cwd=cwd)
                self.assertIn("damaged", said)
                self.assertNotIn("does not know", said)
            self.assertEqual(json.loads(self.t("runs", cwd=path)), [])
            self.repo.script("status.py")


class LeavingTest(LifeTestCase):
    def test_a_plan_or_a_late_decision_does_not_vanish(self):
        path, branch = self.new()
        self.t("decide", "--by", "pm", "--text", "early", cwd=path)
        self.grow(path, "a")
        self.push(path, branch)
        plan = path / ".autopilot/runs/login/計畫.md"
        plan.write_text("plan")
        self.assertIn("計畫.md", self.refused("task.py", "finish", "login"))
        plan.unlink()
        self.t("decide", "--by", "pm", "--text", "late", cwd=path)
        self.t("stage", "done", cwd=path)
        self.assertIn("decisions", self.repo.script("task.py", "finish", "login").stdout)
        self.start("login")
        self.assertIn("late", (path / ".autopilot/runs/login/decisions.md").read_text())


class RouteTest(LifeTestCase):
    def view(self):
        return json.loads((self.state / "flights/s-1.json").read_text())["view"]

    def test_a_route_holds_when_only_ci_is_left(self):
        self.set("ci.wait_for_checks=true")
        self.t("route", "--stop", "fix-1=One", "--stop", "fix-2=Two", "--stop", "fix-3=Three")
        paths = {}
        for n in "123":
            paths[n], _ = self.new("fix-" + n, "fix")
        self.t("stage", "pr", "--pr", "1", "--next", "CI", cwd=paths["1"])
        self.assertEqual((self.view()["phase"], [s["state"] for s in self.view()["stops"]]),
                         ("fly", ["ahead", "now", "ahead"]))
        self.t("stage", "pr", "--pr", "2", "--next", "CI", cwd=paths["2"])
        self.t("stage", "stopped", "--note", "x", cwd=paths["3"])
        self.assertEqual((self.view()["phase"], [s["state"] for s in self.view()["stops"]]),
                         ("hold", ["now", "ahead", "skipped"]))
        for n in "12":
            self.t("stage", "done", cwd=paths[n])
        self.assertEqual(self.view()["phase"], "landed")


class SkillTextTest(unittest.TestCase):
    def text(self, rel):
        return re.sub(r"\s+", " ", (ROOT / rel).read_text(encoding="utf-8"))

    def test_the_skills_go_on_with_a_run_that_is_there_and_record_the_pull_request(self):
        for name in ("quick", "full", "fix"):
            text = self.text("skills/%s/SKILL.md" % name)
            self.assertIn("`run`", text, name)
            self.assertIn("tickets.py stage pr --pr", text, name)


if __name__ == "__main__":
    unittest.main()
