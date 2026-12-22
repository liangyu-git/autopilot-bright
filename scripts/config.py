"""The autopilot profile of a repository: what init decided, read by every mode.

    sh run config.py defaults --scan scan.json     a recommended profile from a scan
    sh run config.py write --scope local|shared    validate stdin JSON and save it
    sh run config.py show                          the profile in effect, merged
    sh run config.py get <dotted.key>              one value
    sh run config.py validate                      problems, exit 1 if any
    sh run config.py permissions [--apply]         the allow rules unattended runs need and the
                                                     token saver's setting; --apply merges them into
                                                     .claude/settings.local.json

local lives in the clone's git directory (every worktree sees it, git never commits it);
shared is .autopilot/profile.json, committed so the team uses the same answers. Local wins.
"""

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TEAM, common_dir, emit, icon_ok, load_profile, main_root, save_profile  # noqa: E402

STYLES = ("bracket-sections", "conventional", "ticket-prefix", "gitmoji", "plain")
MERGE_POLICIES = ("ask", "after-ci")
# What the roles were called up to 0.3.2, saved in every profile although nobody chose it.
OLD_NAMES = {"captain": "Bright", "pm": "Nora", "advisor": "Hugo", "po": "Iris", "ux": "Mia",
             "architect": "Vivianne", "dev": "Jack", "reviewer": "Charlie", "qa": "Sam"}


INSTALLING = re.compile(r"\b(pip3?|npm|pnpm|yarn|bun|uv|poetry|gem|bundle|composer|apt|apt-get|brew)\s+"
                        r"(?:-\S+\s+)*(install|ci|add|sync|require|update)(?=\s|$)")


def only_installs(step):
    return all(INSTALLING.search(part) for part in re.split(r";|&&|\|\|", step) if part.strip())


def plain_form(run):
    """A check without what does not change which tests it runs, to see the same suite in two spellings."""
    words = run.split()
    if words and words[0] in ("docker", "podman", "ssh"):
        return " ".join(words)
    if words[:2] == ["dotnet", "test"]:
        run = re.sub(r"\s(-v|--verbosity|-c|--configuration)[ =:]\S+|\s--(no-build|no-restore|nologo)\b", "", run)
        words = run.split()
    words = [w for w in words if w not in ("-v", "-q", "--verbose", "--quiet", "-B", "--batch-mode", "--no-daemon")]
    # The project's own copy of a build tool is that tool.
    text = re.sub(r"^(sh )?(\./)?(mvn|gradle)w(?= )", r"\3", " ".join(words))
    text = re.sub(r"^(\./)?vendor/bin/", "", text)
    text = re.sub(r"^python3(\.\d+)?\b", "python", text)
    text = re.sub(r"^python -m pytest\b", "pytest", text)
    text = re.sub(r"^(npm|pnpm|yarn|bun) run ", r"\1 ", text)
    return re.sub(r" -t \.(?= |$)", "", text) if " unittest " in text else text


def in_the_way(base, template, user):
    """Whether the base branch leaves no room for the names: git makes no dev/x beside a branch dev."""
    return template.replace("{user}", user).startswith(base + "/")


def defaults(scan):
    """Every answer init would recommend, so a user who accepts them answers nothing."""
    repo = scan.get("repo") or {}
    root = Path(repo.get("root") or ".")
    commit = scan.get("commit") or {}
    style = (commit.get("style") or {}).get("value") or "conventional"
    detected_branch = (scan.get("branch") or {}).get("value") or ""
    base = (scan.get("base_branch") or {}).get("value") or "main"
    user = repo.get("user") or "me"
    if detected_branch == "autopilot/{slug}" or in_the_way(base, detected_branch or "dev/{user}/{slug}", user):
        branch, fix_branch = "autopilot/{slug}", "autopilot/fix-{id}"
    elif detected_branch and "{slug}" in detected_branch:
        branch = detected_branch.replace("{slug}", "autopilot-{slug}")
        fix_branch = detected_branch.replace("{slug}", "autopilot-fix-{id}")
    else:
        branch, fix_branch = "dev/{user}/autopilot-{slug}", "dev/{user}/autopilot-fix-{id}"
    verify = []
    for group in scan.get("commands") or []:
        cmds = group["commands"]
        # One entry point per folder when the project has one; else lint, types, tests.
        entry = next((key for key in ("verify", "check", "ci") if key in cmds), None)
        keys = [k for kind in ("lint", "typecheck", "type-check", "test") for k in cmds if k.split(" ")[0] == kind]
        if entry:
            # A script of package.json speaks for its own language; a Makefile for the whole folder.
            others = [] if cmds[entry].startswith("make ") else [k for k in keys if " " in k]
            keys = [entry] + others
        verify += [{"name": "%s %s" % (group["folder"], key), "cwd": group["folder"], "run": cmds[key]} for key in keys]
    hints = scan.get("rule_hints") or {}
    documented = scan.get("documented_checks") or []
    # What CI checks beyond the project files: test, check, lint and audit steps; builds,
    # packaging and anything that runs a built app are CI's own business.
    from_ci = []
    known = set() if hints.get("never_on_host") else {(e["cwd"], plain_form(e["run"])) for e in verify}
    for entry in scan.get("ci_steps") or []:
        step, cwd = entry["run"], entry["cwd"]
        plain = (cwd, plain_form(step))
        if (re.search(r"\b((py|unit)?tests?|check|verify|lint|audit|rspec|phpunit)\b", step)
                and not only_installs(step)
                and not re.match(r"^[\"']?(\./)?(dist|build|out)/", step) and plain not in known):
            from_ci.append({"name": "ci: " + step[:60], "cwd": cwd, "run": step})
            known.add(plain)
    if documented:
        # The rules name the check to run before sending a change: use exactly that.
        verify = [{"name": "documented: " + c[:60], "cwd": ".", "run": c} for c in documented]
    elif hints.get("never_on_host") and from_ci:
        # The rules keep tools off the host (containers only): the project files' commands
        # would fail there, while CI's own entry points already know how to run things.
        verify = from_ci
    else:
        verify += from_ci
    ci = (scan.get("ci") or {}).get("value") or {}
    return {
        "user": user,
        "base_branch": base,
        "branch_template": branch,
        "fix_branch_template": fix_branch,
        "commit": {
            "style": style if style in STYLES else "plain",
            "sections": commit.get("sections") or [],
            "ai_attribution": "forbidden" if (commit.get("ai_attribution") or {}).get("value") in ("forbidden", "none") else "allowed",
            "examples": commit.get("examples") or [],
        },
        "merge": {
            "method": (scan.get("merge_method") or {}).get("value") or "squash",
            "policy": "ask",
        },
        "pr": {
            "draft": True,
            "language": "en" if hints.get("pr_english") else "auto",
            "title_suffix": " (autopilot)",
            "template": scan.get("pr_template"),
            "mention": [],
        },
        "rules_files": scan.get("rules_files") or [],
        "verify": verify,
        "ci": {"wait_for_checks": bool(ci.get("wait_for_checks")), "command": None, "timeout_minutes": 90},
        # No spaces: the path goes unquoted into permission rules and commands.
        "worktree_dir": "~/%s-autopilot" % (re.sub(r"[^\w.-]+", "-", root.name).strip("-") or "repo"),
        # A new worktree has no installed packages: install them before anything is verified.
        "worktree_setup": [] if hints.get("never_on_host") else [
            run if g["folder"] == "." else "cd %s && %s" % (shlex.quote(g["folder"]), run)
            for g in scan.get("commands") or [] for key, run in g["commands"].items() if key.split(" ")[0] == "install"],
        "worktree_copy": [p for p in (".env", ".env.local") if (root / p).is_file()],
        "docs_to_update": scan.get("docs") or [],
        "team": {role: {"name": t["name"], "icon": t["icon"]} for role, t in TEAM.items()},
        "icons": "emoji",
        "output_dir": ".autopilot",
        # A run's PRD, decisions and records go into the pull request; not for the whole world to
        # read unless the user wants that, nor when nobody can tell who reads it. False keeps them in
        # the clone's git directory.
        "commit_artifacts": repo.get("visibility") in ("PRIVATE", "INTERNAL"),
        # Keep the session that started a run going until the run is done (plugin Stop hook).
        "goal": {"enabled": True, "max_continues": 40},
        # Compact at this share of the auto-compact window (CLAUDE_AUTOCOMPACT_PCT_OVERRIDE in
        # .claude/settings.local.json); every stage is saved on disk, so nothing is lost. 0: off.
        "token_saver": {"compact_at_percent": 50},
        # The row above the status line. words: phrases for a language the plugin does not bring.
        "flight": {"enabled": True, "motion": True, "language": None, "words": {}},
        "deploy": "never",
        "paid_calls": "never",
        "notes": "",
    }


def whole_team(profile):
    """The profile with every role in it, for reading and for changing one of them."""
    chosen = profile.get("team") or {}
    known = {role: dict({"name": t["name"], "icon": t["icon"]}, **(chosen.get(role) or {})) for role, t in TEAM.items()}
    return dict(profile, team=dict(chosen, **known))


def chosen_team(profile):
    """The profile with only what differs from the defaults in `team`, and no `team` when nothing does."""
    team = {}
    for role, entry in (profile.get("team") or {}).items():
        own = {k: v for k, v in entry.items() if v != TEAM.get(role, {}).get(k)}
        if own:
            team[role] = own
    rest = {k: v for k, v in profile.items() if k != "team"}
    return dict(rest, team=team) if team else rest


def without_old_names(profile):
    if profile.get("version", 1) >= 2:
        return profile
    return dict(profile, team={role: {k: v for k, v in entry.items() if (k, v) != ("name", OLD_NAMES.get(role))}
                               for role, entry in (profile.get("team") or {}).items()})


def problems(p):
    out = []
    for key in ("base_branch", "branch_template", "fix_branch_template", "commit", "merge", "pr"):
        if key not in p:
            out.append("missing " + key)
    if "{slug}" not in p.get("branch_template", "{slug}"):
        out.append("branch_template needs {slug}")
    if "{id}" not in p.get("fix_branch_template", "{id}"):
        out.append("fix_branch_template needs {id}")
    for tpl in (p.get("branch_template", ""), p.get("fix_branch_template", "")):
        if re.search(r"[\s~^:?*\[\\]|\.\.|//|^/|/$", tpl):
            out.append("not a valid git branch template: " + tpl)
        elif in_the_way(p.get("base_branch") or "main", tpl, p.get("user") or "me"):
            out.append("%s: git makes no such branch beside the base branch %s; use autopilot/{slug} and "
                       "autopilot/fix-{id}" % (tpl, p.get("base_branch") or "main"))
    if (p.get("commit") or {}).get("style") not in STYLES:
        out.append("commit.style must be one of " + ", ".join(STYLES))
    if (p.get("merge") or {}).get("policy") not in MERGE_POLICIES:
        out.append("merge.policy must be one of " + ", ".join(MERGE_POLICIES))
    for role, entry in (p.get("team") or {}).items():
        if role not in TEAM:
            out.append("unknown team role " + role)
        elif entry.get("icon") and not icon_ok(entry["icon"]):
            out.append("icon for %s is not a single wide emoji (terminals would misalign it)" % role)
        elif not entry.get("name", "x").strip():
            out.append("empty name for " + role)
    for group in p.get("verify") or []:
        if not group.get("run"):
            out.append("verify entry without run: %s" % group)
    pct = (p.get("token_saver") or {}).get("compact_at_percent", 0)
    if not isinstance(pct, int) or not 0 <= pct <= 100:
        out.append("token_saver.compact_at_percent must be 0 (off) to 100")
    if not isinstance((p.get("goal") or {}).get("max_continues", 40), int):
        out.append("goal.max_continues must be a number")
    flight = p.get("flight") or {}
    if any(not isinstance(flight.get(k, True), bool) for k in ("enabled", "motion")):
        out.append("flight.enabled and flight.motion must be true or false")
    words = flight.get("words") or {}
    if not isinstance(words, dict) or any(not isinstance(w, str) for w in words.values()):
        out.append("flight.words must be a map of phrase to text")
    if p.get("icons") not in (None, "emoji", "ascii"):
        out.append("icons must be emoji or ascii")
    return out


def permission_rules(p, plugin_scripts):
    """The narrowest rules that let a run go without a click: the task worktrees as a working
    folder, reads, commits, pushes to the task branches only, the pull request commands, the
    plugin's own scripts and the profile's verify commands. Nothing that merges or throws work away:
    no stash (every worktree of the clone shares one), no restore, and no `gh api`, whose pattern would
    also match a call that writes."""
    user = p.get("user") or "me"
    prefixes = []
    for key in ("branch_template", "fix_branch_template"):
        tpl = (p.get(key) or "").replace("{user}", user)
        prefix = re.split(r"\{(slug|id|type)\}", tpl)[0]
        if prefix and prefix not in prefixes:
            prefixes.append(prefix)
    allow = ["Bash(git %s:*)" % c for c in (
        "status", "diff", "log", "show", "fetch", "rev-parse", "branch --show-current",
        "worktree list", "add", "commit", "rebase", "ls-remote", "check-ref-format")]
    for prefix in prefixes:
        for form in ("git push -q -u origin HEAD:", "git push -q origin HEAD:",
                     "git push -q --force-with-lease origin HEAD:"):
            # "*" and not ":*": the latter only matches at a word boundary, never inside a name.
            allow.append("Bash(%s%s*)" % (form, prefix))
    allow += ["Bash(gh pr %s:*)" % c for c in ("view", "list", "checks", "diff", "create", "ready", "comment", "edit")]
    allow += ["Bash(gh issue view:*)", "Bash(gh issue list:*)", "Bash(gh run view:*)", "Bash(gh auth status:*)"]
    # An installed plugin lives in a folder per version; the rule must outlive an update.
    scripts = re.sub(r"(/plugins/cache/[^/]+/[^/]+)/[^/]+/scripts$", r"\1/*/scripts", str(plugin_scripts))
    allow.append("Bash(sh %s/run *)" % scripts)
    allow.append("Read(/%s/**)" % scripts.rsplit("/", 1)[0])  # the rules and templates
    for group in p.get("verify") or []:
        if group.get("run"):
            allow.append("Bash(%s:*)" % group["run"])
    if (p.get("ci") or {}).get("command"):
        allow.append("Bash(%s:*)" % p["ci"]["command"])
    folder = str(Path(p.get("worktree_dir") or "~/autopilot-worktrees").expanduser())
    allow.append("Edit(/%s/**)" % folder)  # "//" starts an absolute path; covers new files too
    env = {}
    pct = (p.get("token_saver") or {}).get("compact_at_percent", 0)
    if pct:
        env[SAVER] = str(pct)
    # A push that also names the base branch asks, whatever the rules above allow.
    ask = ["Bash(git push *:%s*)" % (p.get("base_branch") or "main")]
    return {"additionalDirectories": [folder], "allow": allow, "ask": ask, "env": env}


def apply_permissions(rules, root):
    path = root / ".claude" / "settings.local.json"
    data = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8").strip() or "{}")
        except ValueError as e:
            raise SystemExit("%s is not valid JSON (%s); nothing was changed. Fix the file (JSON "
                             "takes no comments or trailing commas), then run this again" % (path, e))
    perms = data.setdefault("permissions", {})
    added = 0
    # Rules of releases before 0.2.5, which never matched, and two of 0.3.2 that could drop work.
    perms["allow"] = [r for r in perms.get("allow", [])
                      if not re.match(r"Bash\((python3 \S*/scripts/|git push -q .*HEAD:\S+|git (stash|restore)):\*\)$", r)]
    for key in ("additionalDirectories", "allow", "ask"):
        current = perms.setdefault(key, [])
        for rule in rules[key]:
            if rule not in current:
                current.append(rule)
                added += 1
    for key, value in rules.get("env", {}).items():
        if (data.setdefault("env", {})).get(key) != value:
            data["env"][key] = value
            added += 1
        note = saver_note(root)
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(value + "\n", encoding="utf-8")
    # Claude Code drops a working folder that does not exist when a session starts.
    for folder in rules["additionalDirectories"]:
        Path(folder).mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Personal permissions never go into the repository.
    ignored = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=root).returncode == 0
    if not ignored:
        exclude = common_dir(root) / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("\n/.claude/settings.local.json\n")
    return path, added


SAVER = "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE"


def saver_note(root):
    """The value autopilot gave the token saver's variable, so that it takes back its own and no other."""
    return common_dir(root) / "autopilot" / "token-saver"


def drop_saver(profile, root):
    """Turned off: take our value out of the local settings; one the user set stays."""
    path = root / ".claude" / "settings.local.json"
    if (profile.get("token_saver") or {}).get("compact_at_percent", 0) or not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8").strip() or "{}")
    except ValueError:
        return  # permissions --apply says what is wrong with it
    note = saver_note(root)
    # Releases up to 0.3.2 kept no note, and 50 was what they set unless told otherwise.
    ours = note.read_text(encoding="utf-8").strip() if note.is_file() else "50"
    if (data.get("env") or {}).get(SAVER) == ours:
        del data["env"][SAVER]
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if note.is_file():
        note.unlink()


def exclude_runs(profile, root):
    """Keep the run folders out of git exactly while the profile says so."""
    line = "/%s/runs/" % (profile.get("output_dir") or ".autopilot").strip("/")
    path = common_dir(root) / "info" / "exclude"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    wanted = [x for x in lines if x != line] + ([] if profile.get("commit_artifacts", True) else [line])
    if wanted != lines:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(wanted) + "\n", encoding="utf-8")


def get(p, dotted):
    for part in dotted.split("."):
        if isinstance(p, dict) and part in p:
            p = p[part]
        else:
            raise SystemExit("no such key: " + dotted)
    return p


def from_scan(path=None):
    path = Path(path) if path else common_dir() / "autopilot" / "scan.json"
    if not path.exists():
        raise SystemExit("no scan yet: run scan.py --save first")
    return defaults(json.loads(path.read_text(encoding="utf-8")))


def assign(profile, change):
    """Apply one KEY=JSON change; the key must exist, so a typo is not saved as a new setting."""
    dotted, sep, raw = change.partition("=")
    try:
        value = json.loads(raw)
    except ValueError:
        sep = ""
    if not sep:
        raise SystemExit("--set takes KEY=JSON (a string needs its quotes): " + change)
    *parents, last = dotted.split(".")
    target = get(profile, ".".join(parents)) if parents else profile
    if not isinstance(target, dict) or last not in target:
        raise SystemExit("no such key: " + dotted)
    target[last] = value


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("defaults")
    d.add_argument("--scan", help="a scan file; left out, the one scan.py --save kept")
    w = sub.add_parser("write")
    w.add_argument("--scope", choices=("local", "shared"), default="local")
    w.add_argument("--from", dest="source", choices=("stdin", "defaults", "profile"), default="stdin")
    w.add_argument("--set", action="append", default=[], metavar="KEY=JSON",
                   help='change one dotted key, e.g. ci.wait_for_checks=false or branch_template="feature/{slug}"')
    sub.add_parser("show")
    g = sub.add_parser("get")
    g.add_argument("key")
    sub.add_parser("validate")
    pm = sub.add_parser("permissions")
    pm.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if args.cmd == "defaults":
        emit(from_scan(args.scan))
    elif args.cmd == "write":
        if args.source == "stdin":
            profile = json.load(sys.stdin)
        else:
            profile = from_scan() if args.source == "defaults" else whole_team(without_old_names(load_profile()))
            profile.pop("_scopes", None)
        for change in args.set:
            assign(profile, change)
        found = problems(profile)
        if found:
            raise SystemExit("profile not saved:\n- " + "\n- ".join(found))
        path = save_profile(chosen_team(profile), args.scope)
        exclude_runs(load_profile(), main_root())
        drop_saver(load_profile(), main_root())
        print("saved %s profile: %s" % (args.scope, path))
        if args.scope == "shared":
            print("commit it so the team gets it: git add %s" % path.relative_to(main_root()))
    elif args.cmd == "show":
        profile = load_profile(required=False)
        if profile:
            emit(whole_team(profile))
        else:
            print("no profile: autopilot is not set up in this repository yet (/autopilot:init)")
    elif args.cmd == "get":
        value = get(whole_team(load_profile()), args.key)
        print(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
    elif args.cmd == "permissions":
        # Before the profile is saved, init previews the rules the defaults would need.
        profile = load_profile(required=args.apply) or from_scan()
        rules = permission_rules(profile, str(Path(__file__).resolve().parent))
        if args.apply:
            path, added = apply_permissions(rules, main_root())
            print("added %d rule(s) to %s" % (added, path))
        else:
            emit(rules)
    elif args.cmd == "validate":
        found = problems(load_profile())
        print("\n".join(found) if found else "profile ok")
        sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
