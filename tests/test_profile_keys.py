"""No setting without a reader: a key nobody acts on is a promise nobody keeps."""

import inspect
import re
import unittest

from helpers import CONVENTIONAL, ROOT, SCRIPTS, Repo

import config


class ProfileKeysTest(unittest.TestCase):
    def test_every_default_key_is_read_by_a_script_or_named_in_a_rule(self):
        scripts = "\n".join(p.read_text(encoding="utf-8") for p in SCRIPTS.glob("*.py")).replace(
            inspect.getsource(config.defaults), "")
        rules = "\n".join(p.read_text(encoding="utf-8") for folder in ("skills", "references")
                          for p in (ROOT / folder).rglob("*.md"))
        unread = []
        for key, value in config.defaults({}).items():
            inner = [] if key == "team" or not isinstance(value, dict) else value
            for name in ["", *inner]:
                dotted = key + ("." + name if name else "")
                asked = r"\.get\(\"%s\"|\[\"%s\"\]" % ((name or key,) * 2)
                if not re.search(r"`%s\b" % re.escape(dotted), rules) and not re.search(asked, scripts) \
                        and not (name and re.search(r"`%s`(?=.{0,250}`%s\b)" % (key, name), rules, re.S)):
                    unread.append(dotted)
        self.assertEqual(unread, [])

    def test_a_profile_saved_with_a_key_that_is_gone_stays_valid(self):
        repo = Repo(CONVENTIONAL)
        try:
            profile = config.defaults(repo.scan())
            repo.setup_profile(docs_language="auto", merge=dict(profile["merge"], delete_branch=True))
            self.assertIn("profile ok", repo.script("config.py", "validate").stdout)
            repo.script("config.py", "write", "--from", "profile", "--set", "pr.draft=false")
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
