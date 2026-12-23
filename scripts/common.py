"""Shared helpers: where the repository and its profile are, the team, and small git calls.

Standard library only, Python 3.8+, so the plugin runs wherever Claude Code runs.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

if "AUTOPILOT_PATH" in os.environ:  # set by `run`: what uv changed is for this process alone
    os.environ["PATH"] = os.environ.pop("AUTOPILOT_PATH")
    os.environ["VIRTUAL_ENV"] = os.environ.pop("AUTOPILOT_VIRTUAL_ENV", "")
    if not os.environ["VIRTUAL_ENV"]:
        del os.environ["VIRTUAL_ENV"]

PROFILE_VERSION = 3  # 2: only the names and icons a person chose are in `team`; 3: "never" is an answer, see read_profile()
SHARED_PROFILE = Path(".autopilot") / "profile.json"  # committed, for the whole team
LOCAL_PROFILE = Path("autopilot") / "profile.json"  # inside the git common dir: every
# worktree of the clone sees it, and git never commits it

# Role -> what it is called, its job unless the user gives it a name, and its icon. Icons are single code points with default emoji
# presentation and East Asian width W, so every terminal gives them two columns
# (an icon followed by U+FE0F, such as the airplane, is one column in some terminals).
TEAM = {
    "captain": {"name": "Captain", "icon": "\U0001F6EB", "does": "conducts the run, keeps its state, opens the pull request"},
    "pm": {"name": "PM", "icon": "\U0001F9ED", "does": "writes the PRD and decides scope"},
    "advisor": {"name": "Advisor", "icon": "\U0001F989", "does": "critiques the PRD against what the product already does; decides nothing"},
    "po": {"name": "PO", "icon": "\U0001F4CB", "does": "splits the work into epics and stories, replans when a change lands"},
    "ux": {"name": "UX Designer", "icon": "\U0001F3A8", "does": "decides screens, interaction and copy"},
    "architect": {"name": "Architect", "icon": "\U0001F4D0", "does": "decides technical design, APIs and data"},
    "dev": {"name": "Developer", "icon": "\U0001F4BB", "does": "builds each story with its tests"},
    "reviewer": {"name": "Reviewer", "icon": "\U0001F50D", "does": "reviews every change independently"},
    "qa": {"name": "QA", "icon": "\U0001F41E", "does": "reproduces bugs, finds root causes, proves fixes"},
}

# What the roles were called up to 0.3.2, saved in every profile although nobody chose it.
OLD_NAMES = {"captain": "Bright", "pm": "Nora", "advisor": "Hugo", "po": "Iris", "ux": "Mia",
             "architect": "Vivianne", "dev": "Jack", "reviewer": "Charlie", "qa": "Sam"}


def icon_ok(icon):
    """Whether an icon takes two columns in every terminal."""
    return (
        len(icon) == 1
        and ord(icon) >= 0x1F300
        and unicodedata.east_asian_width(icon) == "W"
    )


def _plain_error(kind, error, trace):
    """One sentence instead of a traceback; AUTOPILOT_DEBUG=1 shows the whole thing."""
    if os.environ.get("AUTOPILOT_DEBUG") or issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, error, trace)
        return
    while trace.tb_next:
        trace = trace.tb_next
    print("autopilot hit a problem it does not know (%s: %s, %s line %d). Run /autopilot:doctor; if it "
          "finds nothing, report it at https://github.com/liangyu-git/autopilot-bright/issues"
          % (kind.__name__, error, os.path.basename(trace.tb_frame.f_code.co_filename), trace.tb_lineno),
          file=sys.stderr)


sys.excepthook = _plain_error


def git(*args, cwd=None, check=True):
    if args[0] == "worktree":
        COMMON.clear()  # a folder becomes another clone's, or nobody's
    try:
        p = subprocess.run(
            ["git", *args],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
    except FileNotFoundError:
        raise SystemExit("git is not installed, or the folder %s does not exist" % (cwd or "."))
    if check and p.returncode:
        raise SystemExit("git %s failed: %s" % (" ".join(args), p.stderr.strip()))
    return p.stdout.strip() if p.returncode == 0 else ""


def repo_root(start=None):
    root = git("rev-parse", "--show-toplevel", cwd=start, check=False)
    if not root:
        raise SystemExit("%s is not inside a git repository. autopilot works in the folder Claude was started "
                         "in: go to the project's folder, start claude there and give the command again"
                         % Path(start or ".").resolve())
    return Path(root)


def main_root(start=None):
    """The main checkout of this clone, also when called from a linked worktree."""
    common = common_dir(start)
    return common.parent if common.name == ".git" else repo_root(start)


COMMON = {}  # folder -> its clone's git folder: one command needs it many times, and it stays the same


def common_dir(start=None):
    here = Path(start or ".").resolve()
    if here not in COMMON:
        # Relative to the folder git ran in. Git before 2.31 has no option for an absolute path, and prints
        # the option it does not know as if it were the answer.
        common = git("rev-parse", "--git-common-dir", cwd=start, check=False)
        if not common:
            return repo_root(start)  # not kept: the folder may become a repository
        COMMON[here] = (here / common).resolve()
    return COMMON[here]


def profile_paths(start=None):
    return {
        "local": common_dir(start) / LOCAL_PROFILE,
        "shared": main_root(start) / SHARED_PROFILE,
    }


def branch_prefixes(p):
    """What the names of autopilot's own branches start with."""
    out = []
    for key, kind in (("branch_template", "feat"), ("fix_branch_template", "fix")):
        name = (p.get(key) or "").replace("{user}", p.get("user") or "me").replace("{type}", kind)
        prefix = re.split(r"\{(?:slug|id)\}", name)[0]
        if prefix and prefix not in out:
            out.append(prefix)
    return out


def in_the_way(branch, template, user):
    """Whether a branch leaves no room for the names: git makes no dev/x beside a branch dev."""
    return template.replace("{user}", user).startswith(branch + "/")


def user_name(start, profile, earlier):
    """The name for {user} in a clone whose own profile has none. `earlier`: the one in the shared profile,
    which releases up to 0.3.2 gave to everybody. It holds while there are branches under it, or a task
    would start again on a second one; then everybody has a name of their own."""
    kept = common_dir(start) / "autopilot" / "user.json"
    name = (read_json(kept) or {}).get("user")
    if name:
        return name
    if earlier and has_branches(start, dict(profile, user=earlier)):
        return earlier
    from scan import account
    name = account(main_root(start))
    write_json(kept, {"user": name})  # it stays the same when the machine is offline or signs in elsewhere
    return name


def has_branches(start, profile):
    """Whether this clone or origin has branches of autopilot under the profile's names."""
    names = [prefix + "*" for prefix in branch_prefixes(profile)]
    return bool(git("for-each-ref", "--count=1", *[ref + n for n in names for ref in ("refs/heads/", "refs/remotes/origin/")],
                    cwd=start, check=False)
                or git("ls-remote", "--heads", "origin", *["refs/heads/" + n for n in names], cwd=start, check=False))


def read_profile(path):
    """One profile file, without the names of the roles that nobody chose; None when there is no file."""
    if not path.is_file():
        return None
    profile = json.loads(path.read_text(encoding="utf-8"))
    if profile.get("version", 1) < 2 and isinstance(profile.get("team"), dict):
        for role, entry in profile["team"].items():
            if isinstance(entry, dict) and entry.get("name") == OLD_NAMES.get(role):
                entry.pop("name", None)
    if profile.get("version", 1) < 3:
        # Until 0.6 "never" was the only value and nobody was asked: it is no answer of the user's.
        profile.update({key: "ask" for key in ("paid_calls", "deploy") if profile.get(key) == "never"})
    return profile


def join_teams(first, second):
    """The names and icons of two teams; the second wins."""
    return {role: dict(first.get(role) or {}, **(second.get(role) or {})) for role in [*first, *(r for r in second if r not in first)]}


def load_profile(start=None, required=True):
    """The local profile over the shared one, key by key at the top level; the team role by role."""
    paths = profile_paths(start)
    merged, found, earlier = {}, [], None
    for scope in ("shared", "local"):
        data = read_profile(paths[scope])
        if data is not None:
            if scope == "shared":
                earlier = data.pop("user", None)
                data.pop("language", None)
            if merged.get("team") and data.get("team"):
                data["team"] = join_teams(merged["team"], data["team"])
            merged.update(data)
            found.append(scope)
    if not found:
        if required:
            raise SystemExit(
                "autopilot is not set up in %s yet; nothing was started or changed. Stop here and tell the "
                "user, in their language: 1. type /autopilot:init (one screen of questions, each with a "
                "recommended answer); 2. then give the same request again, written out ready to paste with "
                "its /autopilot command. Never set it up for them." % main_root(start)
            )
        return None
    if not merged.get("user"):
        merged["user"] = user_name(start, merged, earlier)
    merged.setdefault("language", None)
    merged["_scopes"] = found
    return merged


def read_json(path):
    """The object in a file, or None: not there, empty, cut off half-way, or something else."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_json(path, data):
    """Whole or not at all, also when two processes write at once or the machine stops."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".%s.%d.tmp" % (path.name, os.getpid()))
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(path))


def save_profile(profile, scope, start=None):
    path = profile_paths(start)[scope]
    data = {k: v for k, v in profile.items() if not k.startswith("_")}
    data["version"] = PROFILE_VERSION
    write_json(path, data)
    return path


def slug(text):
    """One spelling for a run's name, whatever a bug tracker calls the bug: EBUG-12 is ebug-12. Letters
    it cannot keep leave a short hash, or two bugs named in Chinese would be one."""
    text = unicodedata.normalize("NFC", text.strip().lower())
    out = re.sub(r"[^a-z0-9._-]+", "-", text)
    if any(c.isalnum() and ord(c) > 127 for c in text):
        out += "-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:6]
    out = re.sub(r"-{2,}", "-", out).strip("-._")
    if not out:
        raise SystemExit("not a slug, it needs letters or digits: " + text)
    return out


def current_branch(cwd=None):
    """The branch of a checkout, also in the middle of a rebase; empty when it is on none."""
    branch = git("symbolic-ref", "--short", "-q", "HEAD", cwd=cwd, check=False)
    for state in () if branch else ("rebase-merge", "rebase-apply"):
        f = Path(cwd or ".") / git("rev-parse", "--git-path", state + "/head-name", cwd=cwd, check=False)
        if f.is_file():
            branch = re.sub(r"^refs/heads/", "", f.read_text(encoding="utf-8").strip())
    return branch if branch != "detached HEAD" else ""


def run_of_branch(runs, branch):
    """The run of a task: of the runs in `runs`, the one made on this branch. A checkout also holds every
    run merged before it. After a change of mind a branch may have two: the open one, else the last. Open is
    what has a marker: merged records say `pr`, for nothing is committed after CI. On no branch at all a
    single run is the one."""
    found = []
    active = common_dir(runs) / "autopilot" / "active" if runs.is_dir() else None
    for f in runs.glob("*/run.json"):
        state = read_json(f)
        if state is None:
            continue
        if not branch or state.get("branch") == branch:
            found.append(((active / (f.parent.name + ".json")).is_file(), state.get("updated_at") or "",
                          f.stat().st_mtime_ns, str(f.parent)))
    return Path(max(found)[3]) if found and (branch or len(found) == 1) else None


def member(profile, role):
    """`icon Name` for a role, or `[Name]` when the profile asks for plain text."""
    entry = dict(TEAM.get(role) or {"name": role, "icon": "\U0001F539"})
    entry.update(((profile or {}).get("team") or {}).get(role) or {})
    if (profile or {}).get("icons") == "ascii":
        return "[%s]" % entry["name"]
    return "%s %s" % (entry["icon"], entry["name"])


def emit(data):
    json.dump(data, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
