"""What the test files share: a throwaway repository (a bare origin and a clone) to run the scripts in."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import config  # noqa: E402


class Repo:
    """A clone of a bare origin with a few commits, inside its own HOME."""

    def __init__(self, subjects, files=None):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.home.mkdir()
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                    "GIT_COMMITTER_EMAIL": "t@t",
                    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}  # no test asks for a new version
        self.origin = base / "origin.git"
        self.root = base / "app"
        self.git("init", "-q", "--bare", str(self.origin), cwd=base)
        self.git("init", "-q", str(self.root), cwd=base)
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("config", "core.hooksPath", "/dev/null")
        for rel, text in (files or {}).items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        for s in subjects:
            self.git("commit", "-q", "--allow-empty", "-m", s)
        self.git("remote", "add", "origin", str(self.origin))
        self.git("push", "-q", "origin", "main")
        self.git("remote", "set-head", "origin", "main")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.root, env=self.env, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True).stdout.strip()

    def script(self, name, *args, stdin=None, cwd=None, check=True):
        command = [sys.executable, str(SCRIPTS / name)] if name != "hooks.py" else ["sh", str(self.guard())]
        p = subprocess.run([*command, *args], cwd=cwd or self.root,
                           env=self.env, input=stdin, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        if check and p.returncode:
            raise AssertionError("%s %s failed:\n%s%s" % (name, args, p.stdout, p.stderr))
        return p

    def guard(self):
        """`hook` as Claude Code starts it, so that every test of a hook also finds what it leaves out wrongly.
        Beside it a `run` that takes this Python and notes that it was asked."""
        folder = Path(self.tmp.name) / "plugin scripts"
        if not folder.is_dir():
            folder.mkdir()
            shutil.copy(str(SCRIPTS / "hook"), str(folder / "hook"))
            (folder / "run").write_text('echo "$3" >> "$(dirname "$0")/started"\nexec "%s" "%s/$2" "$3"\n' % (sys.executable, SCRIPTS))
        return folder / "hook"

    def started(self):
        """The hooks that started Python since this was last asked."""
        noted = self.guard().with_name("started")
        names = noted.read_text().split() if noted.exists() else []
        noted.write_text("")
        return names

    def scan(self):
        return json.loads(self.script("scan.py", "--no-network").stdout)

    def setup_profile(self, **changes):
        profile = config.defaults(self.scan())
        profile["worktree_dir"] = str(Path(self.tmp.name) / "tasks")
        profile["user"] = "ana"
        profile["commit_artifacts"] = True  # as a user chose who wants the records in the project
        profile.update(changes)
        self.script("config.py", "write", "--scope", "local", stdin=json.dumps(profile))
        return profile

    def close(self):
        self.tmp.cleanup()


CONVENTIONAL = ["feat: add login", "fix(api): handle empty body", "docs: explain setup",
                "chore: bump deps", "feat(web): dark mode", "test: cover login"]
