"""Every translated README says what README.md says: same parts, same commands, same links.

    python3 -m unittest discover -s tests
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGLISH = ROOT / "README.md"
TRANSLATIONS = {p.name.split(".")[1]: p for p in sorted((ROOT / "docs").glob("README.*.md"))}
LANGUAGES = {"zh-Hant", "zh-Hans", "ja", "ko", "es", "fr", "de"}
# No native speaker has read these: the page says so and asks for corrections.
UNREVIEWED = {"ja", "ko", "es", "fr", "de"}
COMMANDS = re.compile(r"/autopilot:\w+|/plugin [^\n`]*|claude [-\w][^\n`]*|gh auth login|caffeinate -i")


def read(path):
    return path.read_text(encoding="utf-8")


def blocks(text):
    return re.findall(r"^```\n(.*?)^```$", text, re.S | re.M)


def shape(text):
    """The page without its words: headings, bullets, table rows, bold leads, code blocks, in order."""
    out, in_code = [], False
    for line in text.splitlines():
        if line == "```":
            in_code = not in_code
            out.append("```")
        elif in_code:
            continue
        elif re.match(r"#+ ", line):
            out.append(line.split(" ")[0])
        elif line.startswith("|"):
            out.append("row of %d" % line.count("|"))
        elif line.startswith("- "):
            out.append("- **" if line.startswith("- **") else "-")
        elif line.startswith("**") and "](" not in line:
            out.append("**")
    return out


def links(path):
    """Where a page points, from the root; the language line and the request for corrections aside."""
    out = []
    for line in read(path).splitlines():
        if "](README" in line or "](../README" in line or "](docs/README" in line or line.startswith("<sub>"):
            continue
        for target in re.findall(r"\]\(([^)]+)\)|src=\"([^\"]+)\"", line):
            target = target[0] or target[1]
            if "://" not in target:
                name, _, anchor = target.partition("#")
                target = str((path.parent / name).resolve().relative_to(ROOT)) + ("#" + anchor if anchor else "")
            out.append(re.sub(r"docs/demo/[\w-]+\.svg", "docs/demo/<language>.svg", target))
    return sorted(out)


class ReadmeTest(unittest.TestCase):
    def test_every_language_is_there(self):
        self.assertEqual(set(TRANSLATIONS), LANGUAGES)

    def test_the_parts_are_the_same_in_the_same_order(self):
        for language, path in TRANSLATIONS.items():
            with self.subTest(language):
                self.assertEqual(shape(read(path)), shape(read(ENGLISH)))

    def test_the_commands_are_the_same(self):
        for language, path in TRANSLATIONS.items():
            with self.subTest(language):
                self.assertEqual(sorted(COMMANDS.findall(read(path))), sorted(COMMANDS.findall(read(ENGLISH))))
                for ours, theirs in zip(blocks(read(path)), blocks(read(ENGLISH))):
                    self.assertEqual(len(ours.splitlines()), len(theirs.splitlines()))
                    # Only what a person writes in their own words may differ.
                    for a, b in zip(ours.splitlines(), theirs.splitlines()):
                        if not re.match(r"/autopilot:(quick|full) |cd <|\U0001F6EB", b):
                            self.assertEqual(a, b)

    def test_the_links_are_the_same_and_lead_somewhere(self):
        for path in [ENGLISH, *TRANSLATIONS.values()]:
            with self.subTest(path.name):
                self.assertEqual(links(path), links(ENGLISH))
                for target in re.findall(r"\]\(([^)]+)\)|(?:src)=\"([^\"]+)\"", read(path)):
                    name, _, anchor = (target[0] or target[1]).partition("#")
                    if "://" in name:
                        continue
                    self.assertTrue((path.parent / name).is_file(), name)
                    if anchor:
                        headings = re.findall(r"^#+ (.+)$", read(path.parent / name), re.M)
                        self.assertIn(anchor, [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings])

    def test_every_page_links_every_other_and_shows_its_own_demo(self):
        for language, path in dict(TRANSLATIONS, en=ENGLISH).items():
            with self.subTest(language):
                text = read(path)
                self.assertIn("demo/%s.svg" % language, text)
                for other in LANGUAGES | {"en"}:
                    if other != language:
                        self.assertIn("README.md)" if other == "en" else "README.%s.md)" % other, text)

    def test_a_page_without_a_native_review_asks_for_corrections(self):
        for language, path in TRANSLATIONS.items():
            with self.subTest(language):
                self.assertEqual("<sub>" in read(path), language in UNREVIEWED)

    def test_the_demo_is_described_by_the_words_beside_it(self):
        for language, path in dict(TRANSLATIONS, en=ENGLISH).items():
            with self.subTest(language):
                alt = re.search(r'demo/[\w-]+\.svg"[^>]* alt="([^"]+)"', read(path)).group(1)
                self.assertIn("<title>%s</title>" % alt, read(ROOT / "docs" / "demo" / (language + ".svg")))
                self.assertIn("prefers-reduced-motion", read(ROOT / "docs" / "demo" / (language + ".svg")))


if __name__ == "__main__":
    unittest.main()
