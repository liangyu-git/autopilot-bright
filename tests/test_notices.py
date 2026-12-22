"""What a run tells the user before it starts comes in their language."""

import ast
import json
import re
import subprocess
import sys
import unittest

from helpers import CONVENTIONAL, ROOT, SCRIPTS, Repo

import messages
import rehearse


class NoticesTest(unittest.TestCase):
    def test_every_notice_is_there_in_every_language_with_the_same_blanks(self):
        templates = set()
        for name in ("doctor.py", "hooks.py", "task.py"):
            for node in ast.walk(ast.parse((SCRIPTS / name).read_text(encoding="utf-8"))):
                called = getattr(node.func, "id", "") if isinstance(node, ast.Call) else ""
                if called == "Text" or (called == "say" and isinstance(node.args[0], ast.Constant)):
                    self.assertIsInstance(node.args[0], ast.Constant, "%s line %d" % (name, node.lineno))
                    templates.add(node.args[0].value)
        self.assertGreater(len(templates), 20)
        templates |= {purpose for purpose, _ in rehearse.forms({}, ROOT)}
        self.assertEqual(templates - set(messages.CHINESE), set())
        for english, chinese in messages.CHINESE.items():
            for text in chinese:
                self.assertEqual(re.findall("%[sd]", text), re.findall("%[sd]", english), text)

    def test_commands_are_never_translated(self):
        for english, chinese in messages.CHINESE.items():
            for command in re.findall(r"/autopilot:\w+|git (?:config|remote)(?: --?\w+)*|gh auth \w+|user\.\w+|https?://[\w./]+\w", english):
                for text in chinese:
                    self.assertIn(command, text)

    def setUp(self):
        self.repo = Repo(CONVENTIONAL)
        self.repo.setup_profile(verify=[])

    def tearDown(self):
        self.repo.close()

    def start(self, language, slug):
        return json.loads(self.repo.script("task.py", "start", slug, "--language", language).stdout)

    def test_a_start_speaks_the_language_of_the_request(self):
        self.assertIn("No check is set", " ".join(self.start("fr", "a")["tell_the_user"]))
        self.assertIn("這個專案沒有設定任何檢查", " ".join(self.start("zh-Hant", "b")["tell_the_user"]))
        self.assertIn("这个项目没有设置任何检查", " ".join(self.start("zh-CN", "c")["tell_the_user"]))

    def test_the_hook_speaks_it_too(self):
        for language, lead in (("en", "carries on"), ("zh-Hant", "會繼續"), ("zh-Hans", "会继续")):
            out = subprocess.run([sys.executable, str(SCRIPTS / "hooks.py"), "told"], universal_newlines=True, stdout=subprocess.PIPE,
                                 input=json.dumps({"session_id": "s", "tool_response": {
                                     "stdout": json.dumps(dict(self.start(language, "x-" + language.lower())))}}))
            self.assertIn(lead, json.loads(out.stdout)["systemMessage"])


if __name__ == "__main__":
    unittest.main()
