"""Check that autopilot can run here unattended, and say how to fix what cannot.

    sh run doctor.py [--json] [--remember]

Each check is ok, warn or fail. --remember keeps what the environment looks like now (init does
it at the end); every run compares with it before it starts, see preflight().
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import common_dir, emit, git, load_profile, main_root  # noqa: E402
import config as profile_mod  # noqa: E402

HERE = Path(__file__).resolve().parent


def run(args, cwd=None, timeout=30):
    try:
        p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True, timeout=timeout)
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def gh_accounts():
    text = run(["gh", "auth", "status"])[1]
    return list(dict.fromkeys(re.findall(r"account (\S+)", text)))


def permission(root, account=None):
    """What the active gh account, or another signed-in one, may do in this repository."""
    env = dict(os.environ)
    if account:
        code, token = run(["gh", "auth", "token", "--user", account])
        if code:
            return ""
        env["GH_TOKEN"] = token
    try:
        p = subprocess.run(["gh", "repo", "view", "--json", "viewerPermission", "--jq", ".viewerPermission"],
                           cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.strip()


CAN_WRITE = ("WRITE", "MAINTAIN", "ADMIN")


def github_check(root):
    """(state, detail, fix) for opening pull requests from here."""
    if not shutil.which("gh"):
        return "fail", "gh is not installed, so no run can open a pull request", \
            "install the GitHub CLI (https://cli.github.com), then gh auth login"
    accounts = gh_accounts()
    if not accounts:
        return "fail", "gh is not signed in, so no run can open a pull request", "gh auth login"
    now = permission(root)
    if now in CAN_WRITE:
        return "ok", "can push and open pull requests", ""
    for account in accounts:
        if permission(root, account) in CAN_WRITE:
            return "fail", "the active gh account cannot write to this repository, but %s can" % account, \
                "for this project only, start Claude here with: GH_TOKEN=$(gh auth token --user %s) claude; " \
                "or for the whole machine: gh auth switch --user %s" % (account, account)
    if now:
        return "fail", "no signed-in gh account can write to this repository", \
            "gh auth login with an account that can"
    return "fail", "gh cannot open this repository: runs build and push, but open no pull request", \
        "point origin at GitHub, or gh auth login with an account that has access"


def snapshot(root):
    """What a run depends on and a person may change without thinking of autopilot."""
    from rehearse import bash_hooks
    from scan import ci_run_steps, commands
    from status import plugin_version
    hooks = [[h["command"], h["args"], h["if"]] for h in bash_hooks(root)]
    bodies = [p.read_bytes() for p in sorted((root / ".claude/hooks").glob("*")) if p.is_file()]
    digest = hashlib.sha256(json.dumps(hooks).encode() + b"".join(bodies)).hexdigest()
    checks_found = [commands(root)[0], ci_run_steps(root)]
    # Another version of the plugin may read the same repository in another way.
    return {"plugin": plugin_version(), "email": git("config", "user.email", cwd=root, check=False), "hooks": digest,
            "commands": hashlib.sha256(json.dumps(checks_found).encode()).hexdigest()}


def snapshot_path(root):
    return common_dir(root) / "autopilot" / "environment.json"


def remember(root, state):
    path = snapshot_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def preflight(root, profile):
    """Run in seconds before a run starts: (what stops it, what the user should know).
    Both are sentences for the user, each with its fix."""
    stop, know = [], []

    def say(r):
        return "%s. Fix: %s" % (r["detail"][:1].upper() + r["detail"][1:], r["fix"])

    for r in basics(root) + profile_checks(root, profile):
        if r["state"] == "fail":
            (know if r["check"] == "github" else stop).append(say(r))
        elif r["state"] == "warn" and r["check"] == "verify":
            know.append(say(r))
    try:
        before = json.loads(snapshot_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return stop, know
    now = snapshot(root)
    is_updated = now["plugin"] != before.get("plugin")
    if now["email"] != before.get("email"):
        know.append("The git email changed since init, from %s to %s. Fix, when that was not meant: "
                    "git config user.email %s" % (before.get("email"), now["email"], before.get("email")))
    if now["hooks"] != before.get("hooks"):
        code, text = run([sys.executable, str(HERE / "rehearse.py"), "--repo", str(root)], cwd=root, timeout=120)
        if code:
            stops = "; ".join(re.findall(r"\[STOP\] (.*)", text))
            know.append(("The repository's Claude hooks stop a run at: %s. Fix: /autopilot:doctor"
                         if is_updated or not before.get("hooks") else
                         "The repository's Claude hooks changed since init and now stop: %s. "
                         "Fix: /autopilot:doctor") % stops)
        if is_updated:
            # Without a hash the next run looks again: the hooks still stop it.
            now["hooks"] = "" if code else now["hooks"]
    if is_updated:
        remember(root, dict(now, email=before.get("email")))
    elif now["commands"] != before.get("commands"):
        know.append("The project's test commands or CI changed since init; this run still uses the "
                    "checks saved then. Fix: /autopilot:update")
    return stop, know


def result(out, name, state, detail, fix=""):
    out.append({"check": name, "state": state, "detail": detail, "fix": fix})


def basics(root):
    """The machine and the clone, whatever the profile says."""
    out = []
    who = git("var", "GIT_AUTHOR_IDENT", cwd=root, check=False)
    result(out, "identity", "ok" if who else "fail", "commits are signed as " + who.split(" <")[0] if who
           else "git does not know who you are, so every commit fails",
           "git config --global user.name \"...\" and git config --global user.email \"...\"")
    if not git("rev-parse", "-q", "--verify", "HEAD", cwd=root, check=False):
        result(out, "history", "fail", "the repository has no commit yet", "make and push a first commit")
    if not git("remote", "get-url", "origin", cwd=root, check=False):
        result(out, "remote", "fail", "there is no remote named origin", "git remote add origin <url>, then push")
    else:
        result(out, "github", *github_check(root))
    return out


def profile_checks(root, profile):
    out = []
    found = profile_mod.problems(profile)
    result(out, "profile", "fail" if found else "ok", "; ".join(found) or "valid (%s)" % "+".join(profile["_scopes"]),
           "run /autopilot:init again")
    base = profile.get("base_branch", "main")
    if git("remote", "get-url", "origin", cwd=root, check=False):
        code, _ = run(["git", "ls-remote", "--exit-code", "--heads", "origin", base], cwd=root)
        detail = {0: "base branch %s reachable" % base, 2: "origin has no branch %s any more" % base}.get(
            code, "cannot reach origin")
        result(out, "origin", "ok" if code == 0 else "fail", detail,
               "/autopilot:init to choose the base branch again" if code == 2 else "check the network and your git sign-in")
    wt = Path(profile.get("worktree_dir") or "~/%s-autopilot" % root.name).expanduser()
    parent = next(p for p in (wt, *wt.parents) if p.exists())
    result(out, "worktrees", "ok" if os.access(parent, os.W_OK) else "fail",
           str(wt) if os.access(parent, os.W_OK) else "the task folder %s cannot be written" % wt,
           "/autopilot:init to choose another folder")
    ci = profile.get("ci") or {}
    if not profile.get("verify") and not ci.get("command"):
        result(out, "verify", "warn", "no check is set, so %s" % (
            "only the CI of the pull request tests what a run builds" if ci.get("wait_for_checks")
            else "nothing proves that what a run builds works"),
               "/autopilot:init to name the command that tests this project")
    for group in profile.get("verify") or []:
        words = [w for w in (group.get("run") or "").split() if not re.match(r"^\w+=", w)]
        tool = words[0] if words else ""
        cwd = root / (group.get("cwd") or ".")
        # What the setup of a task's worktree installs is not in this checkout yet.
        local = "/" in tool and ((cwd / tool).exists() or tool.startswith(("vendor/", "node_modules/")))
        if tool and not local and tool not in ("cd", "ssh") and not shutil.which(tool):
            result(out, "verify", "warn", "%s is not installed here, and the check \"%s\" uses it"
                   % (tool, group.get("run")), "install %s, or /autopilot:init to change the check" % tool)
    return out


def checks(root):
    out = basics(root)
    email = git("config", "user.email", cwd=root, check=False)
    known = set(git("log", "-300", "--format=%ae", cwd=root, check=False).splitlines())
    if email and known and email not in known:
        result(out, "email", "warn", "nobody has committed here as %s; autopilot's commits would carry it" % email,
               "for another address in this repository only: git config user.email <address>")
    profile = load_profile(root, required=False)
    if not profile:
        result(out, "profile", "fail", "autopilot is not set up here", "/autopilot:init")
        return out
    out += profile_checks(root, profile)
    code, text = run([sys.executable, str(HERE / "rehearse.py"), "--repo", str(root)], cwd=root, timeout=600)
    last = text.splitlines()[-1] if text else ""
    result(out, "unattended", "ok" if code == 0 else "warn", last or text[-200:],
        "see sh run rehearse.py; init offers command forms or allow rules that avoid the stops")
    if git("status", "--porcelain", cwd=root, check=False):
        result(out, "checkout", "ok", "your checkout has local changes; autopilot never touches it")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--remember", action="store_true")
    args = ap.parse_args()
    root = main_root()
    results = checks(root)
    if args.remember:
        remember(root, snapshot(root))
    if args.json:
        emit(results)
    else:
        for r in results:
            print("[%-4s] %-14s %s" % (r["state"], r["check"], r["detail"]))
            if r["state"] != "ok" and r["fix"]:
                print("        fix: " + r["fix"])
    # A finding is an answer, not an error: only the preflight of a run stops anything.


if __name__ == "__main__":
    main()
