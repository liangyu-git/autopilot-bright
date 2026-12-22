"""What a run is told about its surroundings: changes in the repository, not in the plugin."""

import json
import unittest

from helpers import CONVENTIONAL, ROOT, Repo


class PluginUpdateTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL, {"package.json": '{"scripts": {"test": "true"}}'})
        self.repo.setup_profile()
        self.repo.script("doctor.py", "--remember")
        self.file = self.repo.root / ".git/autopilot/environment.json"

    def tearDown(self):
        self.repo.close()

    def remembered(self, **changes):
        """The state as an earlier plugin kept it, which read the repository in another way."""
        data = dict(json.loads(self.file.read_text()), **changes)
        self.file.write_text(json.dumps({k: v for k, v in data.items() if v is not None}))

    def told(self, slug):
        return " ".join(json.loads(self.repo.script("task.py", "start", slug).stdout)["tell_the_user"])

    def test_a_new_plugin_version_is_no_change_in_the_repository(self):
        for number, plugin in enumerate((None, "0.0.1")):
            self.remembered(plugin=plugin, commands="read another way", hooks="read another way")
            self.assertNotIn("changed since init", self.told("after-update-%d" % number))
        (self.repo.root / "package.json").write_text('{"scripts": {"test": "true", "lint": "true"}}')
        self.assertIn("test commands or CI changed", self.told("later"), "what changes after that is told again")

    def test_a_hook_the_old_version_missed_is_told_without_calling_it_new(self):
        settings = self.repo.root / ".claude/settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash.*", "hooks": [{"type": "command", "command": "exit 2"}]}]}}))
        self.remembered(plugin="0.0.1")
        for slug in ("one", "two"):
            text = self.told(slug)
            self.assertIn("hooks stop a run at", text)
            self.assertNotIn("changed since init", text)

    def test_the_email_is_still_compared_after_an_update(self):
        self.remembered(plugin="0.0.1")
        self.repo.git("config", "user.email", "other@example.com")
        self.assertIn("The git email changed", self.told("one"))
        self.assertIn("The git email changed", self.told("two"))


class NewVersionTest(unittest.TestCase):
    """A curl of the test's own answers, and counts how often it is asked."""

    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile(verify=[{"name": "t", "cwd": ".", "run": "true"}])
        folder = self.repo.root.parent / "bin"
        folder.mkdir()
        self.curl, self.calls = folder / "curl", folder / "calls"
        self.repo.env["PATH"] = "%s:%s" % (folder, self.repo.env["PATH"])
        del self.repo.env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"]

    def tearDown(self):
        self.repo.close()

    def told(self, slug, answer, language="en"):
        self.curl.write_text("#!/bin/sh\necho \"$@\" >> '%s'\n%s\n" % (self.calls, answer))
        self.curl.chmod(0o755)
        out = self.repo.script("task.py", "start", slug, "--language", language)
        return [t for t in json.loads(out.stdout)["tell_the_user"] if "marketplace update" in t]

    def next_day(self):
        (self.repo.root / ".git/autopilot/update.json").write_text('{"asked": "2020-01-01"}')

    def test_a_new_version_is_told_once_a_day(self):
        out = "echo '{\"version\": \"999.10.0\"}'"
        self.assertTrue(self.told("a", out)[0].startswith("autopilot 999.10.0 is out. Fix: "))
        self.assertEqual(self.told("b", out), [])
        self.assertEqual(len(self.calls.read_text().splitlines()), 1)
        self.next_day()
        self.assertIn("autopilot 有新版本 999.10.0", self.told("c", out, "zh-Hant")[0])

    def test_nothing_is_said_and_nothing_stops_without_one(self):
        mine = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"]
        for number, answer in enumerate(("echo '{\"version\": \"%s\"}'" % mine, "echo '{\"version\": \"0.0.9\"}'", "exit 6", "echo '<html>'",
                                         "echo '[]'", "echo '{\"version\": \"../9\"}'", "echo '{\"version\": 9}'")):
            self.assertEqual(self.told("s%d" % number, answer), [], answer)
            self.next_day()

    def test_nobody_is_asked_where_such_traffic_is_off(self):
        self.repo.env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
        self.assertEqual(self.told("a", "echo '{\"version\": \"999.0.0\"}'"), [])
        self.assertFalse(self.calls.exists())


class NoCheckTest(unittest.TestCase):
    def notices(self, **profile):
        repo = Repo(CONVENTIONAL)
        try:
            repo.setup_profile(**profile)
            doctor = [r for r in json.loads(repo.script("doctor.py", "--json").stdout) if r["check"] == "verify"]
            start = json.loads(repo.script("task.py", "start", "one").stdout)["tell_the_user"]
            return " ".join(r["state"] + " " + r["detail"] for r in doctor), " ".join(start)
        finally:
            repo.close()

    def test_a_project_without_a_check_is_said_to_have_none(self):
        doctor, start = self.notices(verify=[])
        self.assertIn("warn no check is set", doctor)
        self.assertIn("No check is set", start)

    def test_a_python_tool_that_is_not_installed_is_named(self):
        def check(run):
            return self.notices(verify=[{"name": "t", "cwd": ".", "run": run}])
        self.assertIn("warn no_such_tool is not installed here", check("python3 -m no_such_tool -q")[0])
        self.assertEqual(check("python3 -m unittest")[0], "")

    def test_a_project_with_a_check_is_not(self):
        for profile in ({"verify": [{"name": "t", "cwd": ".", "run": "git --version"}]},
                        {"verify": [], "ci": {"command": "sh ci.sh"}}):
            self.assertEqual([t for t in self.notices(**profile) if "o check is set" in t], [])


if __name__ == "__main__":
    unittest.main()
