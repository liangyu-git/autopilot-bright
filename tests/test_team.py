"""Roles go by their job; a name is the user's to give."""

import json
import re
import unittest

from helpers import CONVENTIONAL, ROOT, Repo

import common


class RoleNamesTest(unittest.TestCase):
    def test_no_shipped_file_names_a_role_like_a_person(self):
        names = re.compile(r"\b(%s)\b" % "|".join(common.OLD_NAMES.values()))
        files = [ROOT / "README.md"] + [p for folder in ("docs", "skills", "references", "hooks", "scripts", ".claude-plugin")
                                        for p in (ROOT / folder).rglob("*")]
        for path in files:
            if not path.is_file() or path.suffix in (".png", ".pyc") or "types" in path.parts or ".test." in path.name:
                continue
            found = names.findall(path.read_text(encoding="utf-8"))
            if path.name == "common.py":
                self.assertEqual(sorted(found), sorted(common.OLD_NAMES.values()), "only the list itself")
            else:
                self.assertEqual(found, [], path)


class SavedTeamTest(unittest.TestCase):
    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile()
        self.file = self.repo.root / ".git/autopilot/profile.json"

    def tearDown(self):
        self.repo.close()

    def saved(self):
        return json.loads(self.file.read_text(encoding="utf-8"))

    def write(self, *sets):
        self.repo.script("config.py", "write", "--from", "profile", *[x for s in sets for x in ("--set", s)])

    def test_only_what_the_user_chose_is_saved(self):
        self.assertNotIn("team", self.saved())
        self.write('team.captain.name="Ava"', 'team.dev={"name": "Kim", "icon": "\U0001F98A"}')
        self.assertEqual(self.saved()["team"], {"captain": {"name": "Ava"}, "dev": {"name": "Kim", "icon": "\U0001F98A"}})
        self.write("pr.draft=false")
        shown = json.loads(self.repo.script("config.py", "show").stdout)["team"]
        self.assertEqual((shown["captain"]["name"], shown["pm"]["name"], len(shown)), ("Ava", "PM", len(common.TEAM)))
        self.write('team.captain.name="Captain"', 'team.dev={"name": "Developer", "icon": "\U0001F4BB"}')
        self.assertNotIn("team", self.saved())

    def test_names_nobody_chose_become_the_job(self):
        old = {role: {"name": name, "icon": common.TEAM[role]["icon"]} for role, name in common.OLD_NAMES.items()}
        old["qa"]["name"] = old["dev"]["name"]  # a name of another role was typed by somebody
        old["ux"]["icon"] = "\U0001F98A"
        profile = dict(self.saved(), team=old, version=1)
        self.file.write_text(json.dumps(profile), encoding="utf-8")
        self.write()
        self.assertEqual(self.saved()["team"], {"qa": {"name": common.OLD_NAMES["dev"]}, "ux": {"icon": "\U0001F98A"}})
        self.write('team.captain.name="%s"' % common.OLD_NAMES["captain"])
        self.write()
        self.assertEqual(self.saved()["team"]["captain"], {"name": common.OLD_NAMES["captain"]}, "chosen since then")

    def test_the_team_names_the_roles_and_a_machine_keeps_what_differs(self):
        shared = self.repo.root / ".autopilot/profile.json"

        def names():
            team = json.loads(self.repo.script("config.py", "show").stdout)["team"]
            return [team[role]["name"] for role in ("captain", "dev", "pm")]
        self.repo.script("config.py", "write", "--from", "profile", "--scope", "shared", "--set", 'team.captain.name="Ava"')
        self.assertEqual(json.loads(shared.read_text(encoding="utf-8"))["team"], {"captain": {"name": "Ava"}})
        self.assertNotIn("team", self.saved())
        self.write('team.dev.name="Kim"')
        self.assertEqual(self.saved()["team"], {"dev": {"name": "Kim"}})
        self.assertEqual(names(), ["Ava", "Kim", "PM"])
        self.repo.script("config.py", "write", "--from", "profile", "--scope", "shared", "--set", 'team.pm.name="Lee"')
        self.assertEqual(names(), ["Ava", "Kim", "Lee"], "a name given later reaches a machine with names of its own")
        self.write('team.captain.name="Captain"')
        self.assertEqual((names()[0], self.saved()["team"]["captain"]), ("Captain", {"name": "Captain"}), "the job on this machine")
        # A teammate who has not updated yet: every old name is in the local file.
        old = {role: {"name": name, "icon": common.TEAM[role]["icon"]} for role, name in common.OLD_NAMES.items()}
        self.file.write_text(json.dumps({"version": 1, "user": "bob", "team": old}), encoding="utf-8")
        self.assertEqual(names(), ["Ava", "Developer", "Lee"])


if __name__ == "__main__":
    unittest.main()
