"""Check that autopilot can run here unattended, and say how to fix what cannot.

    sh run doctor.py [--json] [--remember]

Each check is ok, warn or fail. --remember keeps what the environment looks like now (init does
it at the end); every run compares with it before it starts, see preflight().
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import common_dir, emit, git, load_profile, main_root, read_json, write_json  # noqa: E402
import config as profile_mod  # noqa: E402
from messages import Text, with_fix  # noqa: E402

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
    return list(dict.fromkeys(re.findall(r"Logged in to \S+ (?:account|as) (\S+)", text)))


def permission(root, account=None):
    """What the active gh account, or another signed-in one, may do in this repository."""
    from scan import remote_info
    env = dict(os.environ)
    _, host, name = remote_info(root)
    if account:
        code, token = run(["gh", "auth", "token", "--user", account])
        if code:
            return ""
        env["GH_TOKEN"] = token
    try:
        p = subprocess.run(["gh", "repo", "view"] + ([name] if host == "github.com" else []) + ["--json", "viewerPermission", "--jq", ".viewerPermission"],
                           cwd=str(root), env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.strip()


CAN_WRITE = ("WRITE", "MAINTAIN", "ADMIN")


def github_check(root):
    """(state, detail, fix) for opening pull requests from here."""
    if not shutil.which("gh"):
        return "fail", Text("gh is not installed, so no run can open a pull request"), \
            Text("install the GitHub CLI (https://cli.github.com), then gh auth login")
    accounts = gh_accounts()
    if not accounts:
        return "fail", Text("gh is not signed in, so no run can open a pull request"), Text("gh auth login")
    now = permission(root)
    if now in CAN_WRITE:
        return "ok", Text("can push and open pull requests"), ""
    for account in accounts:
        if permission(root, account) in CAN_WRITE:
            return "fail", Text("the active gh account cannot write to this repository, but %s can", account), \
                Text("for this project only, start Claude here with: GH_TOKEN=$(gh auth token --user %s) claude; "
                     "or for the whole machine: gh auth switch --user %s", account, account)
    if now:
        return "fail", Text("no signed-in gh account can write to this repository"), \
            Text("gh auth login with an account that can")
    return "fail", Text("gh cannot open this repository: runs build and push, but open no pull request"), \
        Text("point origin at GitHub, or gh auth login with an account that has access")


def snapshot(root):
    """What a run depends on and a person may change without thinking of autopilot."""
    from rehearse import bash_hooks, permissions
    from scan import ci_run_steps, commands
    from status import plugin_version
    hooks = [[h["command"], h["args"], h["if"], h["onFailure"]] for h in bash_hooks(root)]
    bodies = [p.read_bytes() for p in sorted((root / ".claude/hooks").glob("*")) if p.is_file()]
    rules = permissions(root)
    hooks.append([rules["deny"], rules["ask"]])
    digest = hashlib.sha256(json.dumps(hooks).encode() + b"".join(bodies)).hexdigest()
    checks_found = [commands(root)[0], ci_run_steps(root)]
    # Another version of the plugin may read the same repository in another way.
    return {"plugin": plugin_version(), "email": git("config", "user.email", cwd=root, check=False), "hooks": digest,
            "commands": hashlib.sha256(json.dumps(checks_found).encode()).hexdigest()}


def knows_the_checks(root, profile):
    """Whether everything the project offers as a check by now is in the profile already."""
    from scan import ci_run_steps, commands
    found = profile_mod.defaults({"commands": commands(root)[0], "ci_steps": ci_run_steps(root)})["verify"]
    plain = lambda entries: {(e.get("cwd") or ".", profile_mod.plain_form(e["run"])) for e in entries}  # noqa: E731
    return bool(found) and plain(found) <= plain(profile.get("verify") or [])


def snapshot_path(root):
    return common_dir(root) / "autopilot" / "environment.json"


def remember(root, state):
    path = snapshot_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def numbers(version):
    """0.10.0 is later than 0.9.1; None for what is no version."""
    return tuple(map(int, version.split("."))) if re.fullmatch(r"\d+(\.\d+)*", version or "") else None


def newer_version(root):
    """The version of the plugin that is out, when it is later than this one and not on this machine yet.
    Asked, and so told, once a day in a project. Whatever goes wrong: None, a run does not wait for this."""
    from status import PLUGIN_ROOT, plugin_version
    asked = common_dir(root) / "autopilot" / "update.json"
    today = datetime.date.today().isoformat()
    if os.environ.get("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC") or (read_json(asked) or {}).get("asked") == today:
        return None
    try:
        write_json(asked, {"asked": today})
        home = json.loads((PLUGIN_ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["repository"]
        code, text = run(["curl", "-fsSL", "--max-time", "3", home.replace(
            "https://github.com/", "https://raw.githubusercontent.com/") + "/HEAD/.claude-plugin/plugin.json"], timeout=5)
        latest = json.loads(text)["version"] if code == 0 else None
        is_later = numbers(latest) and numbers(latest) > (numbers(plugin_version()) or ())
        # Auto-update puts it beside this one, and the next start of Claude Code takes it.
        return latest if is_later and not (PLUGIN_ROOT.parent / latest).exists() else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def preflight(root, profile, language="en"):
    """Run in seconds before a run starts: (what stops it, what the user should know).
    Both are sentences for the user, in their language, each with its fix."""
    stop, know = [], []

    def tell(detail, fix, to=know):
        to.append(with_fix(detail, fix, language))

    for r in basics(root) + profile_checks(root, profile):
        if r["state"] == "fail":
            tell(r["detail"], r["fix"], know if r["check"] == "github" else stop)
        elif r["check"] == "verify" and "No tests yet" in str(profile.get("notes") or ""):
            continue  # the user chose at init that the first flight adds one
        elif r["state"] == "warn" and r["check"] == "verify":
            tell(r["detail"], r["fix"])
    latest = None if stop else newer_version(root)
    if latest:
        tell(Text("autopilot %s is out", latest),
             Text("when this run is over, in a terminal: claude plugin marketplace update autopilot-bright, then claude plugin "
                  "update autopilot@autopilot-bright; start Claude Code again and type /autopilot:update. To get new versions "
                  "by themselves: /plugin, Marketplaces, autopilot-bright, Turn on auto-update"))
    try:
        before = json.loads(snapshot_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return stop, know
    now = snapshot(root)
    is_updated = now["plugin"] != before.get("plugin")
    if now["email"] != before.get("email"):
        tell(Text("the git email changed since init, from %s to %s", before.get("email"), now["email"]),
             Text("when that was not meant: git config user.email %s", before.get("email")))
    if now["hooks"] != before.get("hooks"):
        code, text = run([sys.executable, str(HERE / "rehearse.py"), "--repo", str(root)], cwd=root, timeout=120)
        if code:
            stops = re.findall(r"\[STOP\] (.*)", text)
            tell(Text("the repository's Claude hooks stop a run at: %s", stops)
                 if is_updated or not before.get("hooks") else
                 Text("the repository's Claude hooks changed since init and now stop: %s", stops),
                 Text("/autopilot:doctor"))
        if is_updated:
            # Without a hash the next run looks again: the hooks still stop it.
            now["hooks"] = "" if code else now["hooks"]
    if is_updated:
        remember(root, dict(now, email=before.get("email")))
    elif now["commands"] != before.get("commands") and knows_the_checks(root, profile):
        remember(root, dict(now, email=before.get("email"), hooks=before.get("hooks")))  # a run added the test and saved its command
    elif now["commands"] != before.get("commands"):
        tell(Text("the project's test commands or CI changed since init; this run still uses the checks saved then"),
             Text("/autopilot:update"))
    return stop, know


def result(out, name, state, detail, fix=""):
    out.append({"check": name, "state": state, "detail": detail, "fix": fix})


def basics(root):
    """The machine and the clone, whatever the profile says."""
    out = []
    who = git("var", "GIT_AUTHOR_IDENT", cwd=root, check=False)
    result(out, "identity", "ok" if who else "fail", "commits are signed as " + who.split(" <")[0] if who
           else Text("git does not know who you are, so every commit fails"),
           Text("git config --global user.name \"...\" and git config --global user.email \"...\""))
    if not git("rev-parse", "-q", "--verify", "HEAD", cwd=root, check=False):
        result(out, "history", "fail", Text("the repository has no commit yet"), Text("make and push a first commit"))
    if not git("remote", "get-url", "origin", cwd=root, check=False):
        result(out, "remote", "fail", Text("there is no remote named origin"),
               Text("git remote add origin <url>, then push"))
    else:
        result(out, "github", *github_check(root))
    return out


# What the shell does by itself.
BUILTIN = {"cd", "ssh", "export", "set", "unset", "test", "[", "true", "false", "echo", "exit", "exec", "ulimit", "umask", "wait"}


def missing_tools(check, cwd):
    """The programs a check starts that are not on this machine, as far as that can be told."""
    from rehearse import split
    out = []
    for ways in split(check) or []:
        try:
            words = shlex.split(ways[-1])
        except ValueError:
            return out
        tool = words[0] if words else ""
        if tool in ("source", "."):
            return out  # an environment of its own, with tools of its own
        if tool == "cd":
            cwd = cwd / "".join(words[1:2])
        # What the setup of a task's worktree installs is not in this checkout yet.
        is_local = "/" in tool and ((cwd / tool).exists() or tool.startswith(("vendor/", "node_modules/")))
        if not tool or tool in BUILTIN or is_local:
            continue
        if not shutil.which(tool):
            out.append(tool)
        elif words[1:2] == ["-m"] and re.match(r"python3?$", tool) and run(
                [tool, "-c", "import importlib.util, sys; sys.exit(not importlib.util.find_spec(sys.argv[1]))",
                 "".join(words[2:3])], cwd=cwd if cwd.is_dir() else None)[0]:
            out.append("".join(words[2:3]))
    return list(dict.fromkeys(out))


def profile_checks(root, profile):
    out = []
    found = profile_mod.problems(profile)
    result(out, "profile", "fail" if found else "ok", Text("the settings are not valid: %s", found) if found
           else "valid (%s)" % "+".join(profile["_scopes"]), Text("run /autopilot:init again"))
    base = profile.get("base_branch", "main")
    if git("remote", "get-url", "origin", cwd=root, check=False):
        code, _ = run(["git", "ls-remote", "--exit-code", "--heads", "origin", "refs/heads/" + base], cwd=root)
        detail = {0: "base branch %s reachable" % base, 2: Text("origin has no branch %s any more", base)}.get(
            code, Text("cannot reach origin"))
        result(out, "origin", "ok" if code == 0 else "fail", detail,
               Text("/autopilot:init to choose the base branch again") if code == 2
               else Text("check the network and your git sign-in"))
    wt = Path(profile.get("worktree_dir") or "~/%s-autopilot" % root.name).expanduser()
    parent = next(p for p in (wt, *wt.parents) if p.exists())
    result(out, "worktrees", "ok" if os.access(parent, os.W_OK) else "fail",
           str(wt) if os.access(parent, os.W_OK) else Text("the task folder %s cannot be written", str(wt)),
           Text("/autopilot:init to choose another folder"))
    ci = profile.get("ci") or {}
    if not profile.get("verify") and not ci.get("command"):
        result(out, "verify", "warn",
               Text("no check is set, so only the CI of the pull request tests what a run builds") if ci.get("wait_for_checks")
               else Text("no check is set, so nothing proves that what a run builds works"),
               Text("/autopilot:init to name the command that tests this project"))
    for group in profile.get("verify") or []:
        for tool in missing_tools(group.get("run") or "", root / (group.get("cwd") or ".")):
            result(out, "verify", "warn", Text("%s is not installed here, and the check \"%s\" uses it",
                                                   tool, group.get("run")),
                   Text("install %s, or /autopilot:init to change the check", tool))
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


def print_clicks(root):
    """The commands of the last runs that waited for a person, whole: what a fix has to look at."""
    runs = []
    for f in (common_dir(root) / "autopilot").glob("runs/*/run.json"):
        state = read_json(f) or {}
        runs.append((f.stat().st_mtime, state.get("slug"), state.get("clicks") or []))
    for f in (common_dir(root) / "autopilot").glob("active/*.json"):
        state = read_json(f) or {}
        runs.append((f.stat().st_mtime, state.get("slug"), state.get("clicks") or []))
    for _, name, clicks in sorted(runs, key=lambda run: run[0])[-5:]:
        if clicks:
            print("run %s waited for a click:" % name)
        for click in clicks:
            is_text = "<<" in click and re.search(r"\{[^{}]*[\"']", click)
            print("  - %s\n    %s" % (click, "why: a quote follows a { in a text, and Claude Code asks about that whatever the rules "
                                     "allow. The text goes into a file instead: --text-file, --script, git commit -F" if is_text else
                                     "is there a rule for it (config.py permissions), or a plainer form (unattended.md)?"))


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
        print_clicks(root)
    # A finding is an answer, not an error: only the preflight of a run stops anything.


if __name__ == "__main__":
    main()
