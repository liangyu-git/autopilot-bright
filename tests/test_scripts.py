"""The plugin's scripts against throwaway repositories (a bare origin and a clone).

    python3 -m unittest discover -s tests
"""

import json
import os
import shutil
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import CONVENTIONAL, ROOT, SCRIPTS, Repo  # noqa: E402

import common  # noqa: E402
import config  # noqa: E402
import scan  # noqa: E402


class IconTest(unittest.TestCase):
    def test_every_default_icon_takes_two_columns(self):
        for role, entry in common.TEAM.items():
            self.assertTrue(common.icon_ok(entry["icon"]), role)

    def test_icons_that_misalign_are_refused(self):
        for icon in ("✈️", "✈", "\U0001F3D7️", "A", "\U0001F468‍\U0001F4BB"):
            self.assertFalse(common.icon_ok(icon), repr(icon))

    def test_names_render_plain_on_request(self):
        self.assertEqual(common.member({"icons": "ascii"}, "captain"), "[Captain]")
        self.assertEqual(common.member({"icons": "ascii"}, "pm"), "[PM]")
        self.assertEqual(common.member({"team": {"dev": {"name": "Jo"}}}, "dev"), "\U0001F4BB Jo")


UNITTEST_FILE = """import unittest
%s


class T(unittest.TestCase):
    def test_x(self):
        self.assertEqual(X, 1)
"""


class ScanPartsTest(unittest.TestCase):
    def test_the_check_the_rules_ask_for_comes_first(self):
        rules = ("2. Run `swift test` to check parsing.\n"
                 "Run `bash scripts/verify.sh` before submitting a change.\n"
                 "Run `python3 ci.py check <PR>` before merging.")
        self.assertEqual(scan.documented_checks(None, rules), ["bash scripts/verify.sh"])
        profile = config.defaults({"documented_checks": ["bash scripts/verify.sh"],
                                   "commands": [{"folder": ".", "commands": {"test": "swift test"}}]})
        self.assertEqual([v["run"] for v in profile["verify"]], ["bash scripts/verify.sh"])

    def test_ci_steps_keep_their_folder_and_skip_scripts_with_control_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            wf = Path(tmp) / ".github/workflows"
            wf.mkdir(parents=True)
            (wf / "ci.yml").write_text(
                "on: [pull_request]\ndefaults:\n  run:\n    shell: bash\n    working-directory: app\n"
                "jobs:\n  t:\n    steps:\n      - run: |\n          if true; then\n            x\n          fi\n"
                "      - name: Tests\n        run: python3 -m pytest\n"
                "      - run: make lint\n        working-directory: lib\n")
            self.assertEqual(scan.ci_run_steps(Path(tmp)),
                             [{"cwd": "app", "run": "python3 -m pytest"}, {"cwd": "lib", "run": "make lint"}])


    def test_a_step_that_reads_the_workflow_env_is_left_to_ci(self):
        with tempfile.TemporaryDirectory() as tmp:
            wf = Path(tmp) / ".github/workflows"
            wf.mkdir(parents=True)
            (wf / "ci.yml").write_text("on: [pull_request]\njobs:\n  t:\n    steps:\n"
                                       "      - run: cargo test $FEATURES\n      - run: cargo test\n")
            self.assertEqual(scan.ci_run_steps(Path(tmp)), [{"cwd": ".", "run": "cargo test"}])

    def test_worktrees_install_packages_and_have_no_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "my app"
            root.mkdir()
            (root / "package.json").write_text('{"scripts": {"test": "vitest"}}')
            (root / "package-lock.json").write_text("{}")
            cmds, _ = scan.commands(root)
            profile = config.defaults({"repo": {"root": str(root)}, "commands": cmds,
                                       "ci_steps": [{"cwd": ".", "run": "npm test"}]})
            self.assertEqual(profile["worktree_setup"], ["npm ci"])
            self.assertEqual(profile["worktree_dir"], "~/my-app-autopilot")
            self.assertEqual([v["run"] for v in profile["verify"]], ["npm run test"])

    def run_suggested_unittest(self, files):
        """The unittest command the scan suggests for a project with these files, after running it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("X = 1\n")
            (root / "tests").mkdir()
            for name, text in files.items():
                (root / "tests" / name).write_text(text)
            cmds, _ = scan.commands(root)
            command = cmds[0]["commands"]["test"]
            args = command.split()
            self.assertEqual(args[0], "python3")
            out = subprocess.run([sys.executable] + args[1:], cwd=str(root), stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, universal_newlines=True)
            self.assertEqual(out.returncode, 0, out.stdout)
            self.assertIn("Ran 1 test", out.stdout)
            return command

    def test_the_unittest_command_runs_without_an_init_file(self):
        command = self.run_suggested_unittest({"test_app.py": UNITTEST_FILE % "from app import X"})
        self.assertEqual(command, "python3 -m unittest discover -s tests")

    def test_the_unittest_command_runs_with_an_init_file_and_relative_imports(self):
        command = self.run_suggested_unittest({
            "__init__.py": "", "helpers.py": "from app import X\n",
            "test_app.py": UNITTEST_FILE % "from .helpers import X"})
        self.assertEqual(command, "python3 -m unittest discover -s tests -t .")

    def test_settings_that_are_not_json_are_left_alone(self):
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile()
            path = repo.root / ".claude/settings.local.json"
            path.parent.mkdir(exist_ok=True)
            path.write_text("{ // mine\n}")
            out = repo.script("config.py", "permissions", "--apply", check=False)
            self.assertNotEqual(out.returncode, 0)
            self.assertIn("not valid JSON", out.stderr)
            self.assertEqual(path.read_text(), "{ // mine\n}")
        finally:
            repo.close()


class LauncherTest(unittest.TestCase):
    def run_it(self, *args, **kw):
        return subprocess.run(["sh", str(SCRIPTS / "run"), *args], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True, input="{}", **kw)

    @unittest.skipIf(any(os.path.exists(p) for p in ("/opt/homebrew/bin/uv", "/usr/local/bin/uv")),
                     "uv is installed for the whole machine")
    def test_without_uv_hooks_stay_silent_and_commands_say_what_to_do(self):
        with tempfile.TemporaryDirectory() as home:
            env = {"PATH": "/usr/bin:/bin", "HOME": home}
            hook = self.run_it("-q", "hooks.py", "stop", env=env)
            self.assertEqual((hook.returncode, hook.stdout, hook.stderr), (0, "", ""))
            out = self.run_it("status.py", env=env)
            self.assertEqual(out.returncode, 127)
            self.assertIn("run --setup", out.stderr)

    @unittest.skipUnless(shutil.which("uv"), "needs uv")
    def test_the_repositorys_own_uv_project_does_not_matter(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "1"\nrequires-python = "==3.1"\n')
            (Path(tmp) / ".python-version").write_text("3.1\n")
            out = self.run_it("config.py", "--help", cwd=tmp)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(sorted(os.listdir(tmp)), [".python-version", "pyproject.toml"])


class PermissionRulesTest(unittest.TestCase):
    def test_rules_match_inside_a_word_and_outlive_an_update(self):
        profile = config.defaults({"repo": {"user": "ana"}})
        rules = config.permission_rules(profile, "/h/.claude/plugins/cache/m/autopilot/0.2.5/scripts")
        self.assertIn("Bash(git push -q origin HEAD:dev/ana/autopilot-*)", rules["allow"])
        self.assertIn("Bash(sh /h/.claude/plugins/cache/m/autopilot/*/scripts/run *)", rules["allow"])
        self.assertIn("Bash(git push *:main*)", rules["ask"])
        self.assertIn("Bash(gh run view:*)", rules["allow"])  # why a check failed

    def test_nothing_is_allowed_that_merges_or_drops_work(self):
        # Every worktree of a clone shares one stash; a restore throws edits away; a pattern for `gh api`
        # also matches the same call with -X DELETE in the middle.
        allow = " ".join(config.permission_rules(config.defaults({}), "/p/scripts")["allow"])
        for words in ("git stash", "git restore", "git reset", "git clean", "gh api", "git merge ", "git merge:", "pr merge"):
            self.assertNotIn(words, allow)


class InitTest(unittest.TestCase):
    def test_init_needs_no_file_of_its_own(self):
        repo = Repo(CONVENTIONAL)
        try:
            early = repo.script("config.py", "write", "--from", "defaults", check=False)
            self.assertIn("scan.py --save", early.stderr)
            repo.script("scan.py", "--no-network", "--save")
            repo.script("config.py", "write", "--from", "defaults", "--set", 'branch_template="feature/{slug}"',
                        "--set", "ci.wait_for_checks=false")
            repo.script("config.py", "write", "--from", "profile", "--set", 'user="zoe"')
            profile = json.loads(repo.script("config.py", "show").stdout)
            self.assertEqual((profile["branch_template"], profile["user"]), ("feature/{slug}", "zoe"))
            for bad in ("brnch=1", "user=zoe", "user"):
                self.assertNotEqual(repo.script("config.py", "write", "--from", "profile", "--set", bad,
                                                check=False).returncode, 0)
            self.assertEqual(repo.git("status", "--porcelain"), "")
        finally:
            repo.close()


class FirstTimeTest(unittest.TestCase):
    """A user who has not set the project up is told what to type; nothing is done for them."""

    def test_a_run_without_a_setup_stops_with_the_lines_to_type(self):
        repo = Repo(CONVENTIONAL)
        try:
            refused = repo.script("task.py", "start", "login", check=False)
            self.assertNotEqual(refused.returncode, 0)
            for part in (str(repo.root.resolve()), "/autopilot:init", "same request again", "Never set it up"):
                self.assertIn(part, refused.stderr)
            self.assertFalse((repo.root / ".git/autopilot").exists())
            outside = repo.script("task.py", "start", "login", cwd=repo.home, check=False)
            self.assertIn("start claude there", outside.stderr)
        finally:
            repo.close()

    def test_records_left_out_of_git_survive_the_worktree(self):
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile()
            repo.script("config.py", "write", "--from", "profile", "--set", "commit_artifacts=false")
            path = Path(json.loads(repo.script("task.py", "start", "a").stdout)["path"])
            repo.script("tickets.py", "new", "--slug", "a", "--mode", "quick", "--request", "Add", cwd=path)
            self.assertEqual(repo.git("status", "--porcelain", cwd=path), "")
            repo.script("task.py", "finish", "a")
            again = Path(json.loads(repo.script("task.py", "start", "a").stdout)["path"])
            self.assertEqual((again / ".autopilot/runs/a/request.md").read_text(), "# Request\n\nAdd\n")
            repo.script("config.py", "write", "--from", "profile", "--set", "commit_artifacts=true")
            self.assertIn(".autopilot", repo.git("status", "--porcelain", cwd=again))
        finally:
            repo.close()


class PreflightTest(unittest.TestCase):
    """What changed after init is told in one sentence with its fix, before anything is made."""

    def setUp(self):
        self.repo = Repo(CONVENTIONAL, {"package.json": '{"scripts": {"test": "true"}}'})
        self.repo.setup_profile()
        self.repo.script("doctor.py", "--remember")

    def tearDown(self):
        self.repo.close()

    def start(self, slug):
        return self.repo.script("task.py", "start", slug, check=False)

    def told(self, slug):
        out = self.start(slug)
        self.assertEqual(out.returncode, 0, out.stderr)
        return " ".join(json.loads(out.stdout)["tell_the_user"])

    def test_nothing_changed_says_nothing_new(self):
        self.assertNotIn("changed since init", self.told("same"))

    def test_changes_are_told_and_the_run_goes_on(self):
        self.repo.git("config", "user.email", "other@example.com")
        self.assertIn("The git email changed", self.told("email"))
        self.assertIn("The git email changed", self.told("email"), "a resumed run is told too")
        (self.repo.root / "package.json").write_text('{"scripts": {"test": "true", "lint": "true"}}')
        self.assertIn("test commands or CI changed", self.told("checks"))
        hook = self.repo.root / ".claude/hooks/ask.sh"
        hook.parent.mkdir(parents=True)
        hook.write_text("cat >/dev/null; exit 2\n")
        (self.repo.root / ".claude/settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "sh %s" % hook}]}]}}))
        self.assertIn("hooks changed since init and now stop", self.told("hooks"))

    def test_what_makes_a_run_impossible_stops_it_before_anything_is_made(self):
        self.repo.git("remote", "set-url", "origin", str(self.repo.root) + "-gone")
        out = self.start("late")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("nothing was changed", out.stderr)
        self.assertIn("Cannot reach origin", out.stderr)
        self.assertIn("Do not start with another base branch", out.stderr)
        self.assertNotIn("Traceback", out.stderr)
        self.assertEqual(self.repo.git("branch", "--list", "*late*"), "")

    def test_an_unknown_problem_is_one_sentence(self):
        path = self.repo.root / ".git/autopilot/profile.json"
        path.write_text("{ broken")
        out = self.repo.script("config.py", "show", check=False)
        self.assertNotIn("Traceback", out.stderr)
        self.assertIn("/autopilot:", out.stderr)


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL, {
            "package.json": json.dumps({"scripts": {"lint": "eslint .", "test": "vitest", "build": "vite build"}}),
            "pnpm-lock.yaml": "",
            "CONTRIBUTING.md": "Please do not add AI co-author trailers. No Claude attribution trailer.",
            ".github/workflows/ci.yml": "on:\n  pull_request:\n",
        })

    def tearDown(self):
        self.repo.close()

    def test_reads_the_conventions(self):
        scan = self.repo.scan()
        self.assertEqual(scan["base_branch"]["value"], "main")
        self.assertEqual(scan["commit"]["style"]["value"], "conventional")
        self.assertEqual(scan["commit"]["ai_attribution"]["value"], "forbidden")
        self.assertEqual(scan["commands"][0]["commands"]["test"], "pnpm run test")
        self.assertTrue(scan["ci"]["value"]["wait_for_checks"])
        self.assertIn("CONTRIBUTING.md", scan["rules_files"])

    def test_bracket_sections_are_read_in_order(self):
        repo = Repo(["[what] Add x\n\n[why] Because.\n\n[how] So."] * 5)
        try:
            commit = repo.scan()["commit"]
            self.assertEqual(commit["style"]["value"], "bracket-sections")
            self.assertEqual(commit["sections"], ["what", "why", "how"])
        finally:
            repo.close()

    def test_defaults_need_no_answers(self):
        profile = config.defaults(self.repo.scan())
        self.assertEqual(config.problems(profile), [])
        self.assertEqual(profile["verify"][0]["run"], "pnpm run lint")
        self.assertEqual(profile["merge"]["policy"], "ask")
        self.assertEqual(profile["team"]["captain"]["name"], "Captain")


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)

    def tearDown(self):
        self.repo.close()

    def test_local_profile_is_shared_by_worktrees_and_never_committed(self):
        self.repo.setup_profile()
        self.assertEqual(self.repo.git("status", "--porcelain"), "")
        shown = json.loads(self.repo.script("config.py", "show").stdout)
        self.assertEqual(shown["_scopes"], ["local"])

    def test_bad_answers_are_not_saved(self):
        profile = config.defaults(self.repo.scan())
        for change, message in (
            ({"branch_template": "dev/{user}/x"}, "{slug}"),
            ({"branch_template": "dev/{user}/a b/{slug}"}, "valid git branch"),
            ({"team": {"dev": {"name": "Jo", "icon": "✈️"}}}, "icon"),
            ({"merge": {"method": "rebase", "policy": "always"}}, "merge.policy"),
        ):
            bad = dict(profile, **change)
            p = self.repo.script("config.py", "write", stdin=json.dumps(bad), check=False)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(message, p.stderr)


class PermissionsTest(unittest.TestCase):
    def test_rules_allow_task_pushes_only_and_stay_out_of_git(self):
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile()
            rules = json.loads(repo.script("config.py", "permissions").stdout)
            pushes = [r for r in rules["allow"] if "git push" in r]
            self.assertTrue(pushes)
            self.assertTrue(all("HEAD:dev/ana/autopilot-" in r for r in pushes), pushes)
            # Reading the merge skill is no merge: neither a rule nor the skill lets `gh pr merge` go without a click.
            self.assertFalse([r for r in rules["allow"] if re.search(r"\bmerge\b(?!-tree --write-tree)", r) and r != "Skill(autopilot:merge)"])
            for skill in (ROOT / "skills").glob("*/SKILL.md"):
                tools = re.search(r"^allowed-tools: (.*)$", skill.read_text(encoding="utf-8"), re.M).group(1)
                self.assertNotIn("merge", tools, skill)
            repo.script("config.py", "permissions", "--apply")
            repo.script("config.py", "permissions", "--apply")
            data = json.loads((repo.root / ".claude/settings.local.json").read_text())
            self.assertEqual(len(data["permissions"]["allow"]), len(set(data["permissions"]["allow"])))
            self.assertEqual(repo.git("status", "--porcelain"), "")
            self.assertEqual(data["env"]["CLAUDE_AUTOCOMPACT_PCT_OVERRIDE"], "50")
        finally:
            repo.close()

    def saver_after(self, *steps, before=None):
        """CLAUDE_AUTOCOMPACT_PCT_OVERRIDE in the settings after `steps`: percentages saved, or "apply"."""
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile()
            path = repo.root / ".claude/settings.local.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"env": dict({"MINE": "1"}, **({"CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": before} if before else {})),
                                        "permissions": {"allow": ["Bash(sh /p/scripts/run *)", "Bash(git stash:*)", "Bash(git stash list)"]}}))
            for step in steps:
                if step == "apply":
                    repo.script("config.py", "permissions", "--apply")
                else:
                    repo.script("config.py", "write", "--from", "profile", "--set", "token_saver.compact_at_percent=%d" % step)
            data = json.loads(path.read_text())
            self.assertEqual(data["env"]["MINE"], "1")
            if "apply" in steps:
                self.assertEqual([r for r in data["permissions"]["allow"] if "stash" in r], ["Bash(git stash list)"])
            return data["env"].get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")
        finally:
            repo.close()

    def test_the_token_saver_goes_when_it_is_turned_off(self):
        self.assertIsNone(self.saver_after("apply", 0))
        self.assertIsNone(self.saver_after(60, "apply", 0))
        self.assertIsNone(self.saver_after(0, before="50"), "an earlier release set it without a note of it")

    def test_a_value_the_user_set_stays(self):
        self.assertEqual(self.saver_after(0, "apply", before="70"), "70")


class HooksTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile()
        self.transcript = Path(self.repo.tmp.name) / "session-a.jsonl"
        command = "python3 /x/scripts/tickets.py new --slug login --mode full --request Add"
        self.transcript.write_text(json.dumps({"input": {"command": command}}) + "\n")
        self.repo.script("tickets.py", "new", "--slug", "login", "--mode", "full", "--request", "Add")

    def tearDown(self):
        self.repo.close()

    def hook(self, name, session="a", **extra):
        event = {"session_id": session, "cwd": str(self.repo.root),
                 "transcript_path": str(self.transcript) if session == "a" else ""}
        event.update(extra)
        out = self.repo.script("hooks.py", name, stdin=json.dumps(event)).stdout.strip()
        return json.loads(out) if out.startswith("{") else out

    def test_the_session_that_started_a_run_is_kept_going_until_it_ends(self):
        blocked = self.hook("stop")
        self.assertEqual(blocked["decision"], "block")
        self.assertIn("stage `setup`", blocked["reason"])
        self.assertEqual(self.hook("stop", session="b"), "")
        self.assertEqual(self.hook("stop", background_tasks=[{"id": "ci", "type": "shell", "command": "sh /x/run checks.py 7"}]), "")
        self.repo.script("tickets.py", "stage", "done")
        self.assertEqual(self.hook("stop"), "")

    def test_what_start_found_is_shown_to_the_user_by_the_hook_itself(self):
        config = json.loads((ROOT / "hooks/hooks.json").read_text())
        command = config["hooks"]["PostToolUse"][0]["hooks"][0]["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT))

        def shown(messages):
            printed = json.dumps({"path": "/x", "tell_the_user": messages}, indent=2)
            event = {"session_id": "a", "tool_response": {"stdout": printed, "stderr": ""}}
            return subprocess.run(["sh", "-c", command], input=json.dumps(event), stdout=subprocess.PIPE,
                                  universal_newlines=True, check=True).stdout
        self.assertIn("It's \"gone\" 100%", json.loads(shown(["It's \"gone\" 100%"]))["systemMessage"])
        self.assertEqual(shown([]), "")

    def test_the_gate_lets_go_after_its_cap_and_counts_again_after_progress(self):
        profile = json.loads(self.repo.script("config.py", "show").stdout)
        profile["goal"] = {"enabled": True, "max_continues": 2}
        self.repo.script("config.py", "write", stdin=json.dumps(profile))
        self.assertTrue(self.hook("stop"))
        self.assertTrue(self.hook("stop"))
        self.assertEqual(self.hook("stop"), "")
        self.repo.script("tickets.py", "stage", "prd", "--next", "Write the PRD")
        self.assertTrue(self.hook("stop"))

    def test_after_a_compaction_the_session_is_told_where_its_run_is(self):
        self.hook("stop")  # binds the run to session a
        context = self.hook("where")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("autopilot run `login`", context)
        self.assertEqual(self.hook("where", session="b"), "")
        self.assertIn("Keep in the summary", self.hook("pre-compact"))

    def test_hooks_do_nothing_outside_a_repository(self):
        out = subprocess.run([sys.executable, str(SCRIPTS / "hooks.py"), "stop"],
                             input=json.dumps({"session_id": "a", "cwd": "/"}), cwd="/",
                             stdout=subprocess.PIPE, universal_newlines=True)
        self.assertEqual((out.returncode, out.stdout), (0, ""))


class TicketsTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile()

    def tearDown(self):
        self.repo.close()

    def test_a_run_from_request_to_done(self):
        t = lambda *a: self.repo.script("tickets.py", *a).stdout.strip()  # noqa: E731
        run = Path(t("new", "--slug", "login", "--mode", "full", "--request", "Add login"))
        (run / "tmp" / "scratch.log").write_text("x")
        self.assertNotIn("scratch.log", self.repo.git("status", "--porcelain", "-uall"))
        self.assertTrue(t("add", "epic", "--title", "Sign in").startswith("E01"))
        t("add", "story", "--epic", "E01", "--title", "Form")
        t("add", "story", "--epic", "E01", "--title", "Session", "--depends", "E01-S01")
        t("mark", "E01-S01", "ready")
        t("mark", "E01-S02", "ready")
        self.assertTrue(t("next").startswith("E01-S01"))
        t("mark", "E01-S01", "done", "--note", "tests pass")
        self.assertTrue(t("next").startswith("E01-S02"))
        self.assertEqual(t("decide", "--by", "ux", "--text", "Use a modal", "--why", "w", "--review"), "D-1")
        self.assertEqual(t("decide", "--by", "architect", "--text", "JWT | cookies"), "D-2")
        t("stage", "build", "--next", "Build E01-S02")
        shown = json.loads(t("show"))
        self.assertEqual(shown["stage"], "build")
        self.assertEqual(shown["decisions"], 2)
        self.assertEqual(shown["decisions_for_review"], 1)
        self.assertEqual(shown["story_counts"], {"done": 1, "ready": 1})


class FlightTest(unittest.TestCase):
    """The file the strip above the status line is drawn from."""

    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile(verify=[{"name": "t", "cwd": ".", "run": "npm test"}])
        self.repo.env["CLAUDE_CODE_SESSION_ID"] = "s-1"
        self.file = self.repo.root / ".git/autopilot/flights/s-1.json"

    def tearDown(self):
        self.repo.close()

    def t(self, *args):
        return self.repo.script("tickets.py", *args).stdout.strip()

    def view(self):
        return json.loads(self.file.read_text())["view"]

    def states(self):
        return [s["state"] for s in self.view()["stops"]]

    def test_stories_are_stops_and_a_blocked_one_is_skipped(self):
        self.t("new", "--slug", "a", "--mode", "full", "--request", "加上匯出")
        flight = json.loads(self.file.read_text())
        self.assertEqual((flight["language"], flight["captain"], flight["checks"]), ("zh-Hant", "Captain", ["npm test"]))
        self.assertEqual((self.view()["phase"], self.view()["stage"]), ("gate", "prd"))
        self.t("add", "epic", "--title", "E")
        for title in ("匯出", "分享", "報表"):
            self.t("add", "story", "--epic", "E01", "--title", title)
        self.t("stage", "build", "--next", "x")
        self.t("mark", "E01-S01", "in-progress")
        self.assertEqual((self.view()["phase"], self.states()), ("fly", ["now", "ahead", "ahead"]))
        self.t("mark", "E01-S01", "done")
        self.t("mark", "E01-S02", "blocked")
        self.t("decide", "--by", "pm", "--text", "x", "--review")
        flight = json.loads(self.file.read_text())
        self.assertEqual((self.states(), self.view()["waiting"]), (["done", "skipped", "ahead"], 1))
        self.assertEqual((flight["event"]["kind"], flight["event"]["name"]), ("skipped", "分享"))
        self.t("mark", "E01-S03", "done")
        self.t("stage", "pr", "--next", "x")
        self.assertEqual(self.view()["phase"], "fly")
        self.t("stage", "done")
        self.assertEqual(self.view()["phase"], "landed")

    def test_a_run_that_stops_says_why_and_the_next_run_starts_over(self):
        self.t("new", "--slug", "a", "--mode", "quick", "--language", "fr", "--request", "Add")
        self.t("stage", "stopped", "--note", "gh is not signed in")
        self.assertEqual((self.view()["phase"], self.view()["note"]), ("stopped", "gh is not signed in"))
        self.t("new", "--slug", "b", "--mode", "quick", "--request", "Add")
        flight = json.loads(self.file.read_text())
        self.assertEqual((list(flight["runs"]), flight["language"]), (["b"], "en"))

    def test_a_list_of_bugs_is_one_flight(self):
        self.t("route", "--stop", "fix-1=Total", "--stop", "fix-2=Crash", "--stop", "fix-3=Typo")
        self.assertEqual(self.states(), ["ahead"] * 3)
        self.t("new", "--slug", "fix-1", "--mode", "fix", "--request", "x")
        self.assertEqual(self.states(), ["now", "ahead", "ahead"])
        self.t("stage", "--run", "fix-1", "done")
        self.t("new", "--slug", "fix-2", "--mode", "fix", "--request", "x")
        self.t("stage", "--run", "fix-2", "stopped", "--note", "could not reproduce")
        self.assertEqual((self.states(), self.view()["phase"]), (["done", "skipped", "ahead"], "fly"))
        self.t("land")
        self.assertEqual((self.states(), self.view()["phase"]), (["done", "skipped", "skipped"], "landed"))

    def test_waiting_for_ci_only_where_there_is_ci(self):
        self.t("new", "--slug", "a", "--mode", "quick", "--request", "Add")
        self.t("stage", "pr", "--pr", "7", "--next", "x")
        self.assertEqual((self.view()["phase"], self.view()["pr"]), ("fly", 7))
        self.repo.setup_profile(ci={"wait_for_checks": True, "command": None, "timeout_minutes": 9})
        self.t("new", "--slug", "b", "--mode", "quick", "--request", "Add")
        self.t("stage", "--run", "b", "pr", "--pr", "8", "--next", "x")
        self.assertEqual(self.view()["phase"], "hold")

    def test_the_plane_never_flies_back(self):
        self.t("new", "--slug", "q", "--mode", "quick", "--request", "Add")
        legs = []
        for args in (["build"], ["verify"], ["review"], ["pr"], ["pr", "--pr", "7"], ["fix"], ["pr"]):
            self.t("stage", *args, "--next", "x")
            legs.append(self.view()["leg"][0])
        self.assertEqual(legs, sorted(legs))

    def test_a_session_at_rest_is_noted(self):
        self.t("new", "--slug", "q", "--mode", "quick", "--request", "Add")
        for tasks, resting in (([], True), ([{"id": "1", "type": "subagent"}], False), ([{"id": "1", "type": "shell"}], True)):
            self.repo.script("hooks.py", "stop", stdin=json.dumps({"session_id": "s-1", "background_tasks": tasks}))
            self.assertEqual(json.loads(self.file.read_text())["resting"], resting)

    def test_no_session_or_switched_off_writes_nothing_and_a_broken_file_stops_nothing(self):
        self.t("new", "--slug", "a", "--mode", "quick", "--request", "Add")
        self.file.write_text("{ broken")
        self.t("stage", "build", "--next", "x")
        self.assertEqual(self.view()["stage"], "build")
        self.file.unlink()
        self.repo.setup_profile(flight={"enabled": False})
        self.t("stage", "review", "--next", "x")
        self.assertFalse(self.file.exists())
        self.repo.setup_profile()
        del self.repo.env["CLAUDE_CODE_SESSION_ID"]
        self.t("stage", "verify", "--next", "x")
        self.assertFalse(self.file.exists())

    def test_the_profile_refuses_a_broken_strip_setting(self):
        for bad in ('flight.enabled="no"', 'flight.words={"to": 1}'):
            r = self.repo.script("config.py", "write", "--from", "profile", "--set", bad, check=False)
            self.assertNotEqual(r.returncode, 0, bad)
            self.assertIn("flight.", r.stdout + r.stderr)

    def test_the_run_belongs_to_the_session_from_its_start(self):
        self.t("new", "--slug", "a", "--mode", "quick", "--request", "Add")
        marker = json.loads((self.repo.root / ".git/autopilot/active/a.json").read_text())
        self.assertEqual(marker["session"], "s-1")


class TaskTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL, {".env": "SECRET=1\n", ".gitignore": ".env\n"})
        self.repo.setup_profile(worktree_copy=[".env"])

    def tearDown(self):
        self.repo.close()

    def test_start_push_finish(self):
        started = json.loads(self.repo.script("task.py", "start", "login").stdout)
        path = Path(started["path"])
        self.assertEqual(started["branch"], "dev/ana/autopilot-login")
        self.assertEqual((path / ".env").read_text(), "SECRET=1\n")
        self.repo.git("commit", "-q", "--allow-empty", "-m", "feat: x", cwd=path)
        refused = self.repo.script("task.py", "finish", "login", check=False)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("unpushed", refused.stderr)
        self.repo.git("push", "-q", "origin", "HEAD:dev/ana/autopilot-login", cwd=path)
        self.repo.git("branch", "-q", "--set-upstream-to", "origin/dev/ana/autopilot-login", cwd=path)
        (path / "notes.txt").write_text("unsaved")
        self.assertNotEqual(self.repo.script("task.py", "finish", "login", check=False).returncode, 0)
        (path / "notes.txt").unlink()
        # Marking the run done after the last push changes only its own state: not unsaved work.
        (path / ".autopilot/runs/login").mkdir(parents=True)
        (path / ".autopilot/runs/login/run.json").write_text("{}")
        self.repo.script("task.py", "finish", "login")
        self.assertFalse(path.exists())
        resumed = json.loads(self.repo.script("task.py", "start", "login").stdout)
        self.assertTrue(resumed["resumed"])

    def test_a_push_counts_even_when_the_clone_does_not_track_the_branch(self):
        path = Path(json.loads(self.repo.script("task.py", "start", "solo").stdout)["path"])
        self.repo.git("commit", "-q", "--allow-empty", "-m", "feat: x", cwd=path)
        self.repo.git("push", "-q", "origin", "HEAD:dev/ana/autopilot-solo", cwd=path)
        # A single-branch clone keeps no origin/<task branch> ref.
        self.repo.git("update-ref", "-d", "refs/remotes/origin/dev/ana/autopilot-solo", cwd=path)
        self.repo.script("task.py", "finish", "solo")
        self.assertFalse(path.exists())

    def test_fix_branches_carry_the_bug_id(self):
        started = json.loads(self.repo.script("task.py", "start", "bug-42", "--kind", "fix", "--id", "42").stdout)
        self.assertEqual(started["branch"], "dev/ana/autopilot-fix-42")


ASK_BARE_PUSH = """#!/bin/sh
cmd=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["tool_input"]["command"])')
case "$cmd" in
  *"git push"*"HEAD:dev/"*) exit 0 ;;
  *"git push"*) echo '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"bare push"}}' ;;
esac
"""


class RehearseTest(unittest.TestCase):
    def test_forms_pass_a_hook_that_asks_on_bare_pushes(self):
        repo = Repo(CONVENTIONAL, {
            ".claude/hooks/push.sh": ASK_BARE_PUSH,
            ".claude/settings.json": json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": "sh .claude/hooks/push.sh"}]}]}}),
        })
        try:
            repo.setup_profile()
            p = repo.script("rehearse.py", "--json", check=False)
            self.assertEqual(p.returncode, 0, p.stdout)
        finally:
            repo.close()

    def test_a_hook_that_asks_on_everything_is_reported(self):
        repo = Repo(CONVENTIONAL, {".claude/settings.json": json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command":
             "echo '{\"hookSpecificOutput\":{\"permissionDecision\":\"ask\",\"permissionDecisionReason\":\"no\"}}'"}]}]}})})
        try:
            repo.setup_profile()
            p = repo.script("rehearse.py", "--json", check=False)
            self.assertEqual(p.returncode, 1)
            self.assertGreater(len(json.loads(p.stdout)["stopping"]), 10)
        finally:
            repo.close()


class StatusDoctorTest(unittest.TestCase):
    def test_status_and_doctor_run(self):
        repo = Repo(CONVENTIONAL)
        try:
            self.assertIn("not set up", repo.script("status.py").stdout)
            repo.setup_profile()
            self.assertIn("\U0001F6EB Captain", repo.script("status.py").stdout)
            doctor = repo.script("doctor.py", "--json", check=False)
            states = {r["check"]: r["state"] for r in json.loads(doctor.stdout)}
            self.assertEqual(states["profile"], "ok")
            self.assertEqual(states["origin"], "ok")
            self.assertEqual(states["unattended"], "ok")
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
