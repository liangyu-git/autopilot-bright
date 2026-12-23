"""What is left out where there is nothing to do: Python in the hooks, and a question git has answered."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import CONVENTIONAL, ROOT, SCRIPTS, Repo

import common
import hooks

NAMES = ("stop", "where", "open", "pre-compact", "cut", "clicked", "call", "hold")


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.state = self.repo.root / ".git/autopilot"

    def tearDown(self):
        self.repo.close()

    def started(self, session="s-1", cwd=None, names=NAMES):
        self.repo.started()
        for name in names:
            event = {"session_id": session, "cwd": str(cwd or self.repo.root), "tool_name": "Bash", "tool_input": {"command": "x"}}
            self.repo.script("hooks.py", name, stdin=json.dumps(event), cwd=cwd)
        return self.repo.started()

    def test_nothing_is_started_where_autopilot_is_not_used(self):
        self.assertEqual(self.started(), [])
        self.assertEqual(self.started(cwd=self.repo.home), [], "nor outside a repository")

    def test_between_runs_only_the_hooks_about_a_click_look(self):
        self.repo.setup_profile()
        self.assertEqual(self.started(), ["clicked", "call"])

    def test_an_open_run_is_seen_by_every_session_and_from_every_folder(self):
        self.repo.setup_profile()
        path = Path(json.loads(self.repo.script("task.py", "start", "login").stdout)["path"])
        self.repo.script("tickets.py", "new", "--slug", "login", "--mode", "quick", "--request", "x", cwd=path)
        (path / "a folder").mkdir()
        for cwd in (self.repo.root, path, path / "a folder"):
            self.assertEqual(self.started(cwd=cwd), list(NAMES))
        self.assertEqual(self.started(session="s-2"), [n for n in NAMES if n != "cut"], "it has no strip")

    def test_after_the_end_the_session_that_has_a_strip_is_still_told(self):
        self.repo.setup_profile()
        self.repo.script("tickets.py", "new", "--slug", "login", "--mode", "quick", "--request", "x")
        self.repo.script("tickets.py", "stage", "done")
        self.assertEqual(self.started(names=("stop", "cut", "hold")), ["stop", "cut"])
        self.assertEqual(self.started(session="s-2", names=("stop", "cut", "hold")), [])

    def test_a_folder_that_is_left_over_is_cleared_up_and_then_nothing_is_started(self):
        self.repo.setup_profile()
        path = Path(json.loads(self.repo.script("task.py", "start", "login").stdout)["path"])
        self.repo.script("task.py", "finish", "login", cwd=path)
        self.repo.script("hooks.py", "stop", stdin=json.dumps({"session_id": "s-2", "cwd": str(self.repo.root)}))
        self.assertFalse(path.exists())
        self.assertFalse((self.state / "leftover").exists())
        self.assertEqual(self.started(session="s-2", names=("stop",)), [])

    def test_what_a_shell_still_stands_in_is_cleared_up_later(self):
        self.repo.setup_profile()
        path = Path(json.loads(self.repo.script("task.py", "start", "login").stdout)["path"])
        self.repo.script("task.py", "finish", "login", cwd=path)
        root = str(self.repo.root)
        code = "import sys; sys.path.insert(0, %r); import task; task.sweep(task.load_profile(%r), task.Path(%r))" % (
            str(SCRIPTS), root, root)
        subprocess.run([sys.executable, "-c", code], cwd=str(path), env=self.repo.env, check=True)
        self.assertTrue(path.exists())
        self.assertTrue((self.state / "leftover").exists())
        self.repo.script("task.py", "list")
        self.assertFalse(path.exists() or (self.state / "leftover").exists())

    def test_the_input_reaches_the_hook_as_it_is(self):
        folder = Path(self.repo.tmp.name) / "echo"
        folder.mkdir()
        (folder / "hook").write_text((SCRIPTS / "hook").read_text())
        (folder / "run").write_text("cat\n")
        self.state.mkdir()
        event = json.dumps({"session_id": "s-1", "a": "100% \\n `x` $HOME 中文 \"'"}, ensure_ascii=False)
        self.assertEqual(subprocess.run(["sh", str(folder / "hook"), "call"], input=event.encode("utf-8"), cwd=str(self.repo.root),
                                        stdout=subprocess.PIPE).stdout.decode("utf-8"), event)

    def test_every_hook_goes_through_it(self):
        entries = [hook["command"] for event in json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"].values()
                   for entry in event for hook in entry["hooks"]]
        names = [c.rsplit(" ", 1)[1] for c in entries if c.startswith('sh "${CLAUDE_PLUGIN_ROOT}/scripts/hook" ')]
        self.assertEqual(sorted(names), sorted(NAMES))
        self.assertEqual(len(entries), len(NAMES) + 1, "`told` reads what start printed before it starts anything")


class CommonDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        common.COMMON.clear()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=str(self.base / "app"), check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_git_is_asked_once_for_each_folder(self):
        (self.base / "app/deep").mkdir(parents=True)
        self.git("init", "-q")
        with mock.patch.object(common.subprocess, "run", wraps=subprocess.run) as run:
            for _ in range(3):
                self.assertEqual(common.common_dir(self.base / "app"), self.base / "app/.git")
                self.assertEqual(common.common_dir(self.base / "app/deep"), self.base / "app/.git")
        self.assertEqual(run.call_count, 2)

    def test_a_folder_that_becomes_a_repository_is_seen(self):
        (self.base / "app").mkdir()
        self.assertIsNone(hooks.git_common_dir(self.base / "app"))
        self.assertIsNone(hooks.git_common_dir(self.base / "gone"))
        self.git("init", "-q")
        self.assertEqual(hooks.git_common_dir(self.base / "app"), self.base / "app/.git")

    def test_a_folder_that_becomes_a_worktree_is_seen(self):
        outer, app = self.base / "outer", self.base / "app"
        app.mkdir()
        self.git("init", "-q")
        self.git("commit", "-q", "--allow-empty", "-m", "a")
        subprocess.run(["git", "init", "-q", str(outer)], check=True, stdout=subprocess.PIPE)
        (outer / "task").mkdir()
        self.assertEqual(common.common_dir(outer / "task"), outer / ".git")
        common.git("worktree", "add", "-q", "--detach", str(outer / "task"), cwd=app)
        self.assertEqual(common.common_dir(outer / "task"), app / ".git")


if __name__ == "__main__":
    unittest.main()
