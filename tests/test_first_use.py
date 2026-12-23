"""What people who used autopilot for the first time ran into (December 2026), so that it does not come back."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from helpers import CONVENTIONAL, ROOT, SCRIPTS, Repo
from test_lifecycle import LifeTestCase
from test_runs import RunTestCase

import config
import look
import rehearse


class DecisionsTest(LifeTestCase):
    def bell(self):
        return json.loads((self.state / "flights/s-1.json").read_text())["view"]["waiting"]

    def test_a_replaced_decision_waits_for_nobody(self):
        path, _ = self.new()
        for text, more in (("CSV with BOM", ["--review"]), ("Newest first", ["--review"]),
                           ("CSV without BOM", ["--review", "--replaces", "D-1"])):
            self.t("decide", "--by", "pm", "--text", text, *more, cwd=path)
        shown = json.loads(self.t("show", cwd=path))
        self.assertEqual((shown["decisions"], shown["to_confirm"], self.bell()), (3, ["D-2", "D-3"], 2))
        # The way it was written before there was an option, and what the user decided needs no confirming.
        self.t("decide", "--by", "pm", "--text", "Oldest first (supersedes D-2 and D-3)", cwd=path)
        self.assertEqual((json.loads(self.t("show", cwd=path))["to_confirm"], self.bell()), ([], 0))
        self.assertIn("D-1, D-2", self.refused("tickets.py", "decide", "--by", "pm", "--text", "x", "--replaces", "D-9", cwd=path))

    def three(self):
        path, _ = self.new()
        for text in ("CSV | with BOM", "Newest first", "No limit"):
            self.t("decide", "--by", "pm", "--text", text, "--why", "w: " + text, "--instead", "other", "--review", cwd=path)
        return path

    def test_the_user_reads_the_decisions_and_the_bell_counts_down(self):
        path = self.three()
        told = self.t("confirm", cwd=path)
        self.assertIn("PM\n  decided: CSV | with BOM\n  why: w: CSV | with BOM\n  instead of: other", told)
        self.assertEqual((told.count("decided:"), self.bell()), (3, 3), "to look settles nothing")
        self.assertIn("confirmed D-1, D-3; still waiting: D-2", self.t("confirm", "d-1,3", cwd=path))
        self.assertEqual((self.bell(), json.loads(self.t("show", cwd=path))["to_confirm"]), (1, ["D-2"]))
        self.assertEqual(self.t("confirm", cwd=path).count("decided:"), 1)
        self.t("stage", "build", "--next", "x", cwd=path)
        self.assertEqual(self.bell(), 1, "it stays so when the run goes on")
        self.assertIn("none is left", self.t("confirm", "all", cwd=path))
        self.assertIn("No decision waits", self.t("confirm", "all", cwd=path))
        self.assertIn("No decision waits", self.t("confirm", cwd=path))
        self.assertEqual(self.bell(), 0)
        self.assertIn("No decision waits for the user", self.t("stage", "done", cwd=path))

    def test_the_log_only_grows(self):
        path = self.three()
        log = Path(path) / ".autopilot/runs/login/decisions.md"
        before = log.read_text(encoding="utf-8")
        self.t("confirm", "D-2", cwd=path)
        self.assertTrue(log.read_text(encoding="utf-8").startswith(before))
        self.assertIn("| D-4 | User | Agreed with D-2 |", log.read_text(encoding="utf-8"))
        self.assertIn("D-1, D-2, D-3, D-4", self.refused("tickets.py", "confirm", "D-9", cwd=path))

    def test_another_window_may_confirm_and_takes_nothing_over(self):
        self.three()
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-2"
        self.assertIn("D-1 of run login", self.t("confirm"))
        self.t("confirm", "D-1")
        self.assertEqual((self.bell(), self.marker()["session"]), (2, "s-1"))
        self.assertFalse((self.state / "flights/s-2.json").exists())

    def test_after_the_end_it_still_counts_and_nothing_rings_again(self):
        self.repo.setup_profile(commit_artifacts=False)
        path = self.three()
        self.t("stage", "done", cwd=path)
        self.hook("stop")
        for step in range(2):
            self.assertIn("still waiting", self.t("confirm", "--run", "login", "D-%d" % (step + 1)))
            self.assertEqual(self.bell(), 2 - step)
            if not step:
                self.repo.script("task.py", "finish", "login", "--force")
        flight = json.loads((self.state / "flights/s-1.json").read_text())
        self.assertEqual((flight["rang"], flight["view"]["phase"], self.hook("stop")), (True, "landed", ""))
        (self.state / "flights/s-1.json").unlink()
        self.assertIn("run that is over: login.", self.t("confirm"))
        self.assertIn("none is left", self.t("confirm", "--run", "login", "all"))
        self.assertFalse((self.state / "flights/s-1.json").exists(), "the strip was put away")
        self.assertIn("no records of a run gone", self.refused("tickets.py", "confirm", "--run", "gone", "all"))

    def test_with_several_runs_the_numbers_need_a_name(self):
        for name in ("one", "two"):
            path = self.start(name)["path"]
            self.t("new", "--slug", name, "--mode", "fix", "--request", "x", cwd=path)
            self.t("decide", "--by", "qa", "--text", "t " + name, "--review", cwd=path)
        self.assertEqual((self.bell(), self.t("confirm", cwd=path).count("decided:")), (2, 2), "what the bell counts")
        self.assertIn("name the run", self.refused("tickets.py", "confirm", "D-1", cwd=path))
        self.t("confirm", "--run", "one", "D-1", cwd=path)
        self.assertEqual(self.bell(), 1)
        self.t("confirm", "all")
        self.assertEqual(self.bell(), 0)

    def test_a_stop_the_user_asked_for_does_not_need_them(self):
        path, _ = self.new()
        self.t("stage", "stopped", "--asked", cwd=path)
        view = json.loads((self.state / "flights/s-1.json").read_text())["view"]
        self.assertEqual((view["phase"], view["asked"]), ("stopped", True))
        self.start("login")
        self.t("stage", "stopped", "--note", "gh", cwd=path)
        self.assertFalse(json.loads((self.state / "flights/s-1.json").read_text())["view"]["asked"])


class FolderTest(LifeTestCase):
    def test_a_named_run_is_refused_in_the_folder_of_another_bug(self):
        first, _ = self.new()
        second = self.start("other")["path"]
        self.assertIn("no run login in", self.refused("tickets.py", "stage", "--run", "login", "fix", "--next", "x", cwd=second))
        self.t("stage", "--run", "login", "fix", "--next", "x", cwd=first)


class NewsTest(LifeTestCase):
    def test_a_landing_rings_once_and_a_stop_the_user_asked_for_does_not(self):
        path, _ = self.new()
        self.assertNotIn("terminalSequence", self.hook("stop"), "it goes on")
        self.t("stage", "pr", "--pr", "7", "--next", "x", cwd=path)
        self.t("stage", "done", cwd=path)
        self.assertIn("arrived: PR #7", json.loads(self.hook("stop"))["terminalSequence"])
        self.assertEqual(self.hook("stop"), "")
        self.t("stage", "change", "--next", "x", cwd=path)
        self.t("stage", "stopped", "--note", "gh", cwd=path)
        self.assertIn("needs you", json.loads(self.hook("stop"))["terminalSequence"])
        self.t("stage", "change", "--next", "x", cwd=path)
        self.t("stage", "stopped", "--asked", cwd=path)
        self.assertEqual(self.hook("stop"), "")

    def test_a_new_session_hears_of_a_run_that_is_not_finished(self):
        self.assertEqual(self.hook("open", session="s-2"), "")
        path, _ = self.new()
        said = json.loads(self.hook("open", session="s-2"))
        self.assertIn("continue", said["systemMessage"])
        self.assertIn("`login`", said["hookSpecificOutput"]["additionalContext"])
        self.t("stage", "stopped", "--asked", cwd=path)
        self.assertEqual(self.hook("open", session="s-2"), "")
        self.repo.script("task.py", "finish", "login", "--force")
        said = json.loads(self.hook("open", session="s-2"))
        self.assertNotIn("systemMessage", said, "they stopped it themselves")
        self.assertIn("`login` (stopped before its end", said["hookSpecificOutput"]["additionalContext"])
        self.assertIn("stopped, not finished: login", self.repo.script("status.py").stdout)
        for stage, rings in (("stopped", True), ("done", False)):
            f = self.repo.root / ".git/autopilot/runs/login/run.json"
            f.write_text(json.dumps(dict(json.loads(f.read_text()), stage=stage), indent=2))
            self.repo.started()
            self.assertEqual((bool(self.hook("open", session="s-2")), self.repo.started()), (rings, ["open"] if rings else []))


class TextFileTest(LifeTestCase):
    def test_a_text_with_a_brace_comes_from_a_file(self):
        path, run = self.new()
        text = Path(path) / ".autopilot/runs/login/tmp/d.txt"
        text.parent.mkdir(parents=True, exist_ok=True)
        text.write_text('text: Answer {"ok": true}\nwhy: `x` and $5\n', encoding="utf-8")
        self.t("decide", "--by", "pm", "--text-file", str(text), cwd=path)
        self.assertIn('{"ok": true}', (Path(path) / ".autopilot/runs/login/decisions.md").read_text(encoding="utf-8"))
        self.assertIn("no file", self.refused("tickets.py", "decide", "--by", "pm", "--text-file", "gone.txt", cwd=path))

    def test_the_doctor_shows_what_waited_and_why(self):
        path, _ = self.new()
        self.hook("clicked", tool_name="Bash", tool_input={"command": "sh x <<'E'\ntext: {'a': 1}\nE"})
        self.hook("clicked", tool_name="Bash", tool_input={"command": "cp a b"})
        said = self.repo.script("doctor.py").stdout
        self.assertRegex(said, r"text: \{'a': 1\} E\n +why: a quote follows")
        self.assertRegex(said, r"cp a b\n +is there a rule")

    def test_a_prompt_between_the_end_and_the_report_rings_too(self):
        path, _ = self.new()
        self.t("stage", "done", cwd=path)
        self.assertIn("needs you: login", json.loads(self.hook("call"))["terminalSequence"])
        self.hook("stop")
        self.assertEqual(self.hook("call"), "", "the report is there")


    def test_a_prompt_before_there_is_a_run_rings_and_is_in_the_report(self):
        talk = Path(self.repo.tmp.name) / "talk.jsonl"
        said = dict(transcript_path=str(talk), tool_name="Bash", tool_input={"command": "R=/x; cat $R/y"})
        talk.write_text("<command-name>/autopilot:status</command-name>")
        self.hook("clicked", **said)
        self.assertEqual(self.hook("call", **said), "", "no run was asked for")
        talk.write_text('<command-name>/clear</command-name> {"skill": "autopilot:status"}')
        self.assertIn("needs you", json.loads(self.hook("call", **said))["terminalSequence"], "a merge waits too")
        talk.write_text("<command-name>/clear</command-name> <command-name>/autopilot:quick</command-name>")
        self.hook("clicked", **said)
        self.assertIn("needs you", json.loads(self.hook("call", **said))["terminalSequence"])
        path, _ = self.new()
        self.hook("clicked", **dict(said, tool_input={"command": "cp a b"}))
        self.assertIn("2 time(s)", self.t("stage", "done", cwd=path))
        self.hook("stop")
        talk.write_text(talk.read_text() + json.dumps({"input": {"command": "sh /x/run tickets.py new --slug login"}}))
        self.assertEqual(self.hook("call", **said), "", "the run is over and told")


class PictureTest(LifeTestCase):
    def test_pictures_hang_beside_the_branches(self):
        self.repo.script("config.py", "write", "--from", "profile", "--set", "commit_artifacts=false")
        path, _ = self.new()
        shot = Path(path) / ".autopilot/runs/login/tmp/wide view.png"
        shot.parent.mkdir(parents=True, exist_ok=True)
        shot.write_bytes(b"\x89PNG one")
        real = self.repo.git("remote", "get-url", "origin")
        self.assertIn("not on GitHub", self.refused("task.py", "pictures", str(shot), cwd=path))
        self.repo.git("remote", "set-url", "origin", "git@github.com:me/shop.git")
        ssh = Path(path).parent.parent / "ssh"  # GitHub, as far as git can tell
        ssh.write_text("#!/bin/sh\nshift\nexec sh -c \"$(echo \"$1\" | sed \"s#'me/shop.git'#'%s'#\")\"\n" % real)
        ssh.chmod(0o755)
        self.repo.env.update(GIT_SSH=str(ssh), GIT_SSH_VARIANT="simple")
        text = self.upload(shot, path)
        first = re.fullmatch(r"!\[wide-view\]\(https://github.com/me/shop/blob/(\w{40})/wide-view.png\?raw=true\)", text).group(1)
        self.assertIn(first, self.repo.git("ls-remote", real, "refs/autopilot/pictures/login"))
        self.assertNotIn("pictures", self.repo.git("ls-remote", "--heads", real))
        shot.write_bytes(b"\x89PNG two")
        second = re.search(r"\w{40}", self.upload(shot, path)).group()
        self.assertEqual(self.repo.git("rev-parse", second + "^"), first, "what an older text shows stays")
        self.assertIn("no picture", self.refused("task.py", "pictures", "/etc/hosts", cwd=path))
        kept = shot.parent.parent / "pictures/a.png"
        kept.parent.mkdir()
        kept.write_bytes(b"\x89PNG")
        self.t("stage", "done", cwd=path)
        self.repo.git("push", "-q", "origin", "HEAD:" + self.repo.git("branch", "--show-current", cwd=path), cwd=path)
        said = self.repo.script("task.py", "finish", "login").stdout
        self.assertRegex(said, r"pictures are kept: \n/.*/runs/login/pictures/a.png")
        self.assertIn("refs/autopilot/pictures/login", self.repo.script("config.py", "remove").stdout)

    def upload(self, shot, path):
        return self.repo.script("task.py", "pictures", str(shot), cwd=path).stdout.strip()


    def test_no_message_wakes_a_subagent_while_several_runs_are_open(self):
        self.new()
        self.assertEqual(self.hook("hold"), "", "one run, one folder")
        other = self.start("other")["path"]
        self.t("new", "--slug", "other", "--mode", "fix", "--request", "x", cwd=other)
        self.assertEqual(json.loads(self.hook("hold"))["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(self.hook("hold", agent_id="a1"), "", "a subagent's own word to the captain")
        self.assertEqual(self.hook("hold", session="s-2"), "")


class ClickTest(LifeTestCase):
    def test_what_waited_for_a_click_is_in_the_report(self):
        path, _ = self.new()
        self.hook("clicked", tool_name="Bash", tool_input={"command": "curl  localhost\n:3000"})
        self.hook("clicked", tool_name="Write", tool_input={"file_path": "/x/a.md"})
        self.hook("clicked", tool_name="AskUserQuestion", tool_input={"questions": []})
        self.hook("clicked", session="s-2", tool_name="Bash", tool_input={"command": "somebody else"})
        said = self.t("stage", "done", cwd=path)
        self.assertIn("2 time(s)", said)
        self.assertRegex(said, r"- \d\d:\d\d Bash: curl localhost :3000\n- \d\d:\d\d Write: /x/a.md")
        self.assertEqual(len(json.loads(self.t("show", cwd=path))["clicks"]), 2)
        self.assertEqual(self.hook("clicked", tool_name="Bash", tool_input={}), "", "no run is open any more")

    def test_a_prompt_nobody_answers_rings_and_says_so_in_the_title(self):
        self.assertEqual(self.hook("call"), "")
        self.new()
        sequence = json.loads(self.hook("call"))["terminalSequence"]
        self.assertRegex(sequence, "^\x1b\\]0;\U0001F514 autopilot needs you: login\x07\x07$")
        self.assertEqual(self.hook("call", session="s-2"), "")

    def test_a_run_that_was_interrupted_stays_paused_on_disk(self):
        self.new()
        self.hook("cut")
        self.assertTrue(json.loads((self.state / "flights/s-1.json").read_text())["resting"])

    def test_the_hooks_are_there(self):
        hooks = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
        for event, name, matcher in (("Interrupt", "cut", None), ("PermissionRequest", "clicked", None),
                                     ("Notification", "call", "permission_prompt")):
            self.assertTrue(hooks[event][0]["hooks"][0]["command"].endswith('/scripts/hook" ' + name))
            self.assertEqual(hooks[event][0].get("matcher"), matcher)


class OwnFolderTest(RunTestCase):
    """The user looks at the result in their own folder, with the branch itself."""

    def look_at(self, branch):
        self.repo.git("fetch", "-q", "origin")
        self.repo.git("switch", "-q", "-C", branch, "origin/" + branch)

    def finished(self, slug):
        path, branch = self.run_on(slug)
        self.t("stage", "done", cwd=path)
        self.repo.script("task.py", "finish", slug, "--force")
        return branch

    def test_the_next_change_goes_on_although_the_user_stands_on_the_branch(self):
        branch = self.finished("login")
        self.look_at(branch)
        (self.repo.root / "notes.txt").write_text("mine")
        before = self.repo.git("rev-parse", "HEAD")
        started = json.loads(self.repo.script("task.py", "start", "login", "--language", "en").stdout)
        self.assertEqual((started["branch"], started["resumed"]), (branch, True))
        self.assertIn("git switch main", " ".join(started["tell_the_user"]))
        self.assertEqual(self.repo.git("rev-parse", "HEAD"), before, "the same files")
        self.assertEqual((self.repo.root / "notes.txt").read_text(), "mine")
        self.assertEqual(self.repo.git("branch", "--show-current"), "")

    def test_work_in_the_users_folder_is_never_moved_away_from_its_branch(self):
        branch = self.finished("login")
        self.look_at(branch)
        (self.repo.root / "login.txt").write_text("changed by hand")
        self.assertIn("not committed", self.refused("task.py", "start", "login"))
        self.repo.git("commit", "-q", "-am", "fix: by hand")
        self.assertIn("not pushed", self.refused("task.py", "start", "login"))
        self.assertEqual(self.repo.git("branch", "--show-current"), branch)

    def tidy(self, *slugs):
        return self.repo.script("task.py", "tidy", *slugs).stdout

    def there(self, branch):
        return bool(self.repo.git("ls-remote", "--heads", "origin", branch)), bool(self.repo.git("branch", "--list", branch))

    def test_after_the_merge_nothing_is_left(self):
        for how in ("merge", "squash"):
            slug = "by-" + how
            branch = self.finished(slug)
            tip = self.repo.git("rev-parse", branch)
            self.merge(branch, how)
            self.repo.git("push", "-q", "origin", tip + ":refs/heads/" + branch)  # GitHub leaves it when it is not told to delete
            self.repo.git("reset", "-q", "--hard", "HEAD~1")
            said = self.tidy(slug)
            self.assertIn("deleted the merged branch", said)
            self.assertIn("newest main", said)
            self.assertEqual(self.there(branch), (False, False), said)
            self.assertEqual(self.repo.git("rev-parse", "HEAD"), self.repo.git("rev-parse", "origin/main"))
            self.assertIn("no branch", self.tidy(slug))

    def test_from_the_branch_or_from_none_the_user_comes_back_to_the_base(self):
        for detach in (False, True):
            slug = "seen-%s" % detach
            branch = self.finished(slug.lower())
            tip = self.repo.git("rev-parse", branch)
            self.merge(branch, "merge")
            self.repo.git("push", "-q", "origin", tip + ":refs/heads/" + branch)
            self.look_at(branch)
            if detach:
                self.repo.git("checkout", "-q", "--detach")
            self.assertIn("newest main", self.tidy(slug.lower()))
            self.assertEqual(self.repo.git("branch", "--show-current"), "main")

    def test_what_is_not_merged_or_not_saved_stays(self):
        branch = self.finished("login")
        self.assertIn("not merged", self.tidy("login"))
        self.assertEqual(self.there(branch), (True, True))
        self.merge(branch, "merge")
        (self.repo.root / "login.txt").write_text("mine")
        head = self.repo.git("rev-parse", "HEAD")
        self.assertIn("stays as it is", self.tidy("login"))
        self.assertEqual((self.repo.git("rev-parse", "HEAD"), (self.repo.root / "login.txt").read_text()), (head, "mine"))
        self.repo.git("checkout", "-q", "--", "login.txt")
        self.repo.git("switch", "-q", "-c", "own-work")
        self.assertIn("stays there", self.tidy("login"))
        self.assertEqual(self.repo.git("branch", "--show-current"), "own-work")

    def test_commits_on_no_branch_are_not_left_behind(self):
        branch = self.finished("login")
        self.merge(branch, "merge")
        self.repo.git("checkout", "-q", "--detach")
        self.grow(self.repo.root, "alone.txt")
        head = self.repo.git("rev-parse", "HEAD")
        self.assertIn("nowhere else", self.tidy("login"))
        self.assertEqual(self.repo.git("rev-parse", "HEAD"), head)

    def test_files_are_removed_only_in_a_task_and_only_when_git_has_them(self):
        path, _ = self.run_on("login")
        self.assertIn("no task's folder", self.refused("task.py", "remove", "x"))
        (path / "new.txt").write_text("nowhere else")
        self.refused("task.py", "remove", "new.txt", cwd=path)
        self.assertTrue((path / "new.txt").exists())
        self.repo.script("task.py", "remove", "login.txt", cwd=path)
        self.assertFalse((path / "login.txt").exists())


class AnswersTest(unittest.TestCase):
    """Every answer init offers has a place in the profile."""

    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.addCleanup(self.repo.close)

    def test_titles_alone_and_a_draft_that_stays_one(self):
        self.repo.setup_profile()
        self.repo.script("config.py", "write", "--from", "profile", "--set", 'commit.body="never"', "--set", 'pr.draft="keep"')
        profile = json.loads(self.repo.script("config.py", "show").stdout)
        self.assertEqual((profile["commit"]["body"], profile["pr"]["draft"]), ("never", "keep"))
        self.assertNotIn("\n", rehearse.commit_example(profile))
        for wrong in ('commit.body="some"', 'pr.draft="later"', "serve={}"):
            p = self.repo.script("config.py", "write", "--from", "profile", "--set", wrong, check=False)
            self.assertNotEqual(p.returncode, 0, wrong)

    def test_a_history_of_titles_gets_titles(self):
        self.assertEqual(config.defaults(self.repo.scan())["commit"]["body"], "never")
        for n in range(3):
            self.repo.git("commit", "-q", "--allow-empty", "-m", "feat: x%d\n\nCo-Authored-By: A <a@b.c>" % n)
        self.repo.git("push", "-q", "origin", "main")
        self.assertEqual(config.defaults(self.repo.scan())["commit"]["body"], "never", "a trailer is no text")
        for n in range(3):
            self.repo.git("commit", "-q", "--allow-empty", "-m", "feat: y%d\n\nBecause it was missing." % n)
        self.repo.git("push", "-q", "origin", "main")
        self.assertEqual(config.defaults(self.repo.scan())["commit"]["body"], "useful")

    def test_how_the_pages_are_shown_is_found_and_allowed(self):
        def served(files):
            repo = Repo(CONVENTIONAL, files)
            try:
                return repo.scan()["serve"]
            finally:
                repo.close()
        package = lambda **scripts: json.dumps({"scripts": scripts})  # noqa: E731
        self.assertEqual(served({"package.json": package(start="node server.js"), "server.js": "server.listen(3010, f)"}),
                         {"cwd": ".", "run": "npm run start", "url": "http://localhost:3010/"})
        self.assertEqual(served({"web/package.json": package(dev="vite", start="node x.js")}),
                         {"cwd": "web", "run": "npm run dev", "url": "http://localhost:5173/"})
        self.assertIsNone(served({"package.json": package(start="node worker.js"), "worker.js": "work()"}))
        self.assertIsNone(served({"index.html": "<p>"}))
        profile = dict(config.defaults({}), serve={"cwd": ".", "run": "npm run start", "url": "http://localhost:3000/"})
        self.assertTrue(any("npm run start" in rule for rule in config.permission_rules(profile, "/p/scripts")["allow"]))

    def test_without_uv_the_first_command_of_init_is_no_error(self):
        env = dict(self.repo.env, PATH="/usr/bin:/bin")
        p = subprocess.run(["sh", str(SCRIPTS / "run"), "--which"], env=env, stdout=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout.strip() == "none" or p.stdout.strip().endswith("uv"), p.stdout)


class RemoveTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.addCleanup(self.repo.close)
        self.settings = self.repo.root / ".claude/settings.local.json"

    def remove(self, *args, **kwargs):
        return self.repo.script("config.py", "remove", *args, **kwargs)

    def test_it_takes_out_what_it_put_in_and_nothing_else(self):
        self.settings.parent.mkdir()
        own = {"permissions": {"allow": ["Bash(git status:*)", "Bash(make:*)"]}, "env": {config.SAVER: "80", "A": "1"}, "model": "opus"}
        self.settings.write_text(json.dumps(own))
        self.repo.setup_profile(commit_artifacts=False)
        said = self.repo.script("config.py", "permissions", "--apply").stdout
        self.assertIn("info/exclude: /.autopilot/runs/, /.claude/settings.local.json", said, "nobody looks there, so it is said")
        self.assertNotEqual(json.loads(self.settings.read_text()), own)
        folder = Path(json.loads(self.repo.script("config.py", "show").stdout)["worktree_dir"])
        self.assertTrue(folder.is_dir())
        plan = self.remove().stdout
        self.assertIn("would remove", plan)
        self.assertTrue((self.repo.root / ".git/autopilot/profile.json").exists(), "asked first")
        self.remove("--apply")
        self.assertEqual(json.loads(self.settings.read_text()), own)
        self.assertFalse((self.repo.root / ".git/autopilot").exists())
        self.assertFalse(folder.exists())
        self.assertNotIn("/.autopilot/runs/", (self.repo.root / ".git/info/exclude").read_text())
        self.assertIn("nothing of autopilot", self.remove().stdout)

    def test_a_test_command_that_joins_later_is_allowed_too_when_the_tests_were(self):
        rules = lambda: json.loads(self.settings.read_text())["permissions"]["allow"]  # noqa: E731
        add = lambda run: self.repo.script("config.py", "write", "--from", "profile", "--set", "verify=" + json.dumps(  # noqa: E731
            [{"name": "tests", "cwd": ".", "run": run}])).stdout
        self.repo.setup_profile()
        self.assertNotIn("allowed without", add("node --test"), "nobody said yes")
        self.assertFalse(self.settings.exists())
        self.repo.script("config.py", "permissions", "--apply")
        data = json.loads(self.settings.read_text())
        dropped = data["permissions"]["allow"].pop(0)  # the user's own change
        self.settings.write_text(json.dumps(data))
        self.assertIn("pytest", add("python3 -m pytest"))
        self.assertTrue(any("pytest" in rule for rule in rules()))
        self.assertFalse(any("node --test" in rule for rule in rules()))
        self.assertNotIn(dropped, rules())

    def test_the_note_about_a_missing_test_goes_when_there_is_one(self):
        self.repo.setup_profile(notes="Use tabs. No tests yet: the first run adds the first one and saves its command in verify.", verify=[])
        self.repo.script("config.py", "write", "--from", "profile", "--set", 'verify=[{"name": "t", "cwd": ".", "run": "make test"}]')
        self.assertEqual(self.repo.script("config.py", "get", "notes").stdout.strip(), "Use tabs.")

    def test_a_settings_file_that_was_only_ours_goes_too(self):
        self.repo.setup_profile()
        self.repo.script("config.py", "permissions", "--apply")
        self.remove("--apply")
        self.assertFalse(self.settings.parent.exists(), "nor an empty folder")
        self.assertEqual(self.repo.git("status", "--porcelain"), "")

    def test_a_task_that_is_still_there_keeps_everything(self):
        self.repo.setup_profile()
        self.repo.script("task.py", "start", "login")
        p = self.remove("--apply", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("login", p.stderr)
        self.assertTrue((self.repo.root / ".git/autopilot/profile.json").exists())


class LookTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, str(self.folder), True)
        patch = mock.patch.object(look, "repo_root", lambda: self.folder)
        patch.start()
        self.addCleanup(patch.stop)

    def test_it_opens_only_this_machine_and_this_checkout(self):
        (self.folder / "a.html").write_text("<p>")
        self.assertTrue(look.address(str(self.folder / "a.html")).startswith("file://"))
        for good in ("http://localhost:3000/", "http://127.0.0.1:1", "http://app.localhost:8080/x"):
            self.assertEqual(look.address(good), good)
        for bad in ("https://example.com", "http://localhost.example.com/", "http://10.0.0.1/", "file:///etc/passwd", "/etc/passwd",
                    "../x.html"):
            with self.assertRaises(SystemExit, msg=bad):
                look.address(bad)
        with self.assertRaises(SystemExit):
            look.inside("/tmp/elsewhere.png")

    def test_it_waits_for_a_server_and_gives_up(self):
        class Page(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_error(404)

            def log_message(self, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d/" % server.server_port
        self.assertEqual(look.is_up(url, 5), 404, "it answers, and that is what counts")
        server.shutdown()
        server.server_close()
        self.assertIsNone(look.is_up(url, 0.2))

    @unittest.skipUnless(look.browser(), "no browser here")
    def test_a_picture_has_the_width_that_was_asked_for_and_the_state_the_script_makes(self):
        page = self.folder / "a.html"
        page.write_text("<body style='margin:0;background:#000'>")
        out = self.folder / "deep/a.png"
        size = lambda: tuple(int.from_bytes(out.read_bytes()[n:n + 4], "big") for n in (16, 20))  # noqa: E731
        look.shot(look.browser(), look.address(str(page)), out, 390, 300, "")
        dark = out.read_bytes()
        self.assertEqual(size(), (390, 300))
        look.shot(look.browser(), look.address(str(page)), out, 390, 300, "document.body.style.background = '#fff'")
        self.assertNotEqual(out.read_bytes(), dark)
        with self.assertRaises(SystemExit) as failed:
            look.shot(look.browser(), look.address(str(page)), out, 390, 300, "nothing.here()")
        self.assertIn("nothing is not defined", str(failed.exception))


if __name__ == "__main__":
    unittest.main()
