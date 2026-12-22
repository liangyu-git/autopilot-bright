"""Check that autopilot can run here unattended, and say how to fix what cannot.

    sh run doctor.py [--json]

Each check is ok, warn or fail. Exit code 1 when any check fails.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import emit, git, load_profile, main_root  # noqa: E402
import config as profile_mod  # noqa: E402

HERE = Path(__file__).resolve().parent


def run(args, cwd=None, timeout=30):
    try:
        p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True, timeout=timeout)
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def checks(root):
    out = []

    def add(name, state, detail, fix=""):
        out.append({"check": name, "state": state, "detail": detail, "fix": fix})

    add("python", "ok" if sys.version_info >= (3, 8) else "fail", sys.version.split()[0],
        "install Python 3.8 or newer")
    code, version = run(["git", "--version"])
    add("git", "ok" if code == 0 else "fail", version, "install git")
    who = git("var", "GIT_AUTHOR_IDENT", cwd=root, check=False)
    add("identity", "ok" if who else "fail", "commits are signed as " + who.split(" <")[0] if who
        else "git does not know who you are, so every commit fails",
        "git config --global user.name \"...\" and user.email \"...\"")
    email = git("config", "user.email", cwd=root, check=False)
    known = set(git("log", "-300", "--format=%ae", cwd=root, check=False).splitlines())
    if email and known and email not in known:
        add("email", "warn", "nobody has committed here as %s; autopilot's commits would carry it" % email,
            "for another address in this repository only: git config user.email <address>")
    if not git("rev-parse", "-q", "--verify", "HEAD", cwd=root, check=False):
        add("history", "fail", "the repository has no commit yet", "make and push a first commit")
    if not git("remote", "get-url", "origin", cwd=root, check=False):
        add("remote", "fail", "there is no remote named origin", "git remote add origin <url>, then push")
    elif shutil.which("gh"):
        # The active account may be another one than the repository needs (work and personal).
        code, text = run(["gh", "repo", "view", "--json", "viewerPermission", "--jq", ".viewerPermission"], cwd=root)
        if code != 0:
            add("github", "fail", "gh cannot open this repository: runs build and push, but cannot open a "
                "pull request", "point origin at GitHub, or gh auth switch / gh auth login to an account with access")
        elif text not in ("WRITE", "MAINTAIN", "ADMIN"):
            add("github", "fail", "the active gh account can only read this repository, so it cannot push or "
                "open a pull request", "gh auth switch --user <the account that can write>")
    profile = load_profile(root, required=False)
    if not profile:
        add("profile", "fail", "none", "run /autopilot:init")
        return out
    found = profile_mod.problems(profile)
    add("profile", "fail" if found else "ok", "; ".join(found) or "valid (%s)" % "+".join(profile["_scopes"]),
        "run /autopilot:init again")
    code, _ = run(["git", "ls-remote", "--exit-code", "--heads", "origin", profile.get("base_branch", "main")], cwd=root)
    add("origin", "ok" if code == 0 else "fail", "base branch %s reachable" % profile.get("base_branch")
        if code == 0 else "cannot read origin/%s" % profile.get("base_branch"), "check the remote and your credentials")
    if shutil.which("gh"):
        code, text = run(["gh", "auth", "status"], cwd=root)
        add("gh", "ok" if code == 0 else "fail", "signed in" if code == 0 else text[-200:], "gh auth login")
    else:
        add("gh", "fail", "gh is not installed", "install the GitHub CLI: https://cli.github.com")
    wt = Path(profile.get("worktree_dir") or "~/%s-autopilot" % root.name).expanduser()
    parent = wt if wt.exists() else wt.parent
    add("worktrees", "ok" if os.access(parent, os.W_OK) else "fail", str(wt), "choose a writable worktree_dir")
    for group in profile.get("verify") or []:
        words = [w for w in (group.get("run") or "").split() if not re.match(r"^\w+=", w)]
        tool = words[0] if words else ""
        cwd = root / (group.get("cwd") or ".")
        local = tool.startswith(("./", "../", "/")) and (cwd / tool).exists()
        if tool and not local and tool not in ("cd", "ssh") and not shutil.which(tool):
            add("verify: " + group.get("name", tool), "warn", "%s is not on PATH here" % tool,
                "fine when the command runs it elsewhere (a container, a server); else install it")
    code, text = run([sys.executable, str(HERE / "rehearse.py"), "--repo", str(root)], cwd=root, timeout=600)
    last = text.splitlines()[-1] if text else ""
    add("unattended", "ok" if code == 0 else "warn", last or text[-200:],
        "see sh run rehearse.py; init offers command forms or allow rules that avoid the stops")
    if git("status", "--porcelain", cwd=root, check=False):
        add("checkout", "ok", "your checkout has local changes; autopilot never touches it")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = main_root()
    results = checks(root)
    if args.json:
        emit(results)
    else:
        for r in results:
            print("[%-4s] %-14s %s" % (r["state"], r["check"], r["detail"]))
            if r["state"] != "ok" and r["fix"]:
                print("        fix: " + r["fix"])
    sys.exit(1 if any(r["state"] == "fail" for r in results) else 0)


if __name__ == "__main__":
    main()
