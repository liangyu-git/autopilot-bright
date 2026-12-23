"""The autopilot profile of a repository: what init decided, read by every mode.

    sh run config.py defaults --scan scan.json     a recommended profile from a scan
    sh run config.py write [--scope local|shared] [--from stdin|defaults|profile] [--set KEY=JSON ...]
                                                   validate and save; --from: the JSON on stdin (when left out),
                                                     the recommended profile, or the saved one with the settings a
                                                     new version adds; --set changes one dotted key, e.g.
                                                     --set ci.wait_for_checks=false --set 'base_branch="develop"'
    sh run config.py show                          the profile in effect, merged
    sh run config.py get <dotted.key>              one value
    sh run config.py validate                      problems, exit 1 if any
    sh run config.py remove [--apply]              what autopilot put into this clone, and with --apply takes it out
                                                     again; before the plugin is uninstalled
    sh run config.py permissions [--apply]         the allow rules unattended runs need and the
                                                     token saver's setting; --apply merges them into
                                                     .claude/settings.local.json

local lives in the clone's git directory (every worktree sees it, git never commits it);
shared is .autopilot/profile.json, committed so the team uses the same answers. Local wins, and beside a
shared one holds only the name of its user and what differs.
"""

import argparse
import copy
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (TEAM, branch_prefixes, common_dir, emit, git, has_branches, icon_ok, in_the_way, join_teams, load_profile,  # noqa: E402
                    main_root, profile_paths, read_json, read_profile, save_profile, write_json)
from rehearse import READ_ONLY, has_ours, split  # noqa: E402
from scan import is_check  # noqa: E402

STYLES = ("bracket-sections", "conventional", "ticket-prefix", "gitmoji", "plain")
MERGE_POLICIES = ("ask", "after-ci")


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
        keys = [k for kind in ("verify", "check", "lint", "typecheck", "type-check", "test")
                for k in cmds if k.split(" ")[0] == kind]
        if entry:
            # A script of package.json speaks for its own language; a Makefile for the whole folder.
            others = [] if cmds[entry].startswith("make ") else [k for k in keys if " " in k and not k.endswith(" script")]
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
        if is_check(step) and plain not in known:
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
        # What to speak when a command comes without words of the user's. Their own, like the name: never the team's.
        "language": None,
        "base_branch": base,
        "branch_template": branch,
        "fix_branch_template": fix_branch,
        "commit": {
            "style": style if style in STYLES else "plain",
            "sections": commit.get("sections") or [],
            "ai_attribution": "forbidden" if (commit.get("ai_attribution") or {}).get("value") in ("forbidden", "none") else "allowed",
            "examples": commit.get("examples") or [],
            # "never" where hardly a commit has a text below its title; "useful": when the title does not say it all.
            "body": "useful" if style == "bracket-sections" or commit.get("bodies", 1) > 0.1 else "never",
        },
        "merge": {
            "method": (scan.get("merge_method") or {}).get("value") or "squash",
            "policy": "ask",
        },
        "pr": {
            # True: a draft until everything is verified. "keep": it stays one, the user marks it ready. False: never one.
            "draft": True,
            "language": "en" if hints.get("pr_english") else "auto",
            "title_suffix": " (autopilot)",
            "template": scan.get("pr_template"),
            # Screenshots go to a ref of their own on origin, so that the pull request can show them.
            "pictures": True,
            "mention": [],
        },
        "rules_files": scan.get("rules_files") or [],
        "verify": verify,
        # How to see the project's pages here, for screenshots: {"cwd", "run", "url"}.
        "serve": None if hints.get("never_on_host") else scan.get("serve"),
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
        # False: a run's PRD, decisions and records stay in the clone's git directory, and the pull request's text
        # says what matters of them. True: they are committed, and stay in the base branch after the merge. One
        # person's tool leaves no files in everybody's repository unless that is wanted.
        "commit_artifacts": False,
        # Keep the session that started a run going until the run is done (plugin Stop hook).
        "goal": {"enabled": True, "max_continues": 40},
        # Compact at this share of the auto-compact window (CLAUDE_AUTOCOMPACT_PCT_OVERRIDE in
        # .claude/settings.local.json); every stage is saved on disk, so nothing is lost. 0: off.
        "token_saver": {"compact_at_percent": 50},
        # The row above the status line. words: phrases for a language the plugin does not bring.
        "flight": {"enabled": True, "motion": True, "language": None, "words": {}},
        # Theirs to allow: "ask" when a run needs it, "allowed" always, "never" without a question.
        "deploy": "ask",
        "paid_calls": "ask",
        "notes": "",
    }


def whole_team(profile):
    """The profile with every role in it, for reading and for changing one of them."""
    return dict(profile, team=join_teams({role: {"name": t["name"], "icon": t["icon"]} for role, t in TEAM.items()},
                                         profile.get("team") or {}))


def chosen_team(profile, shared=None):
    """The profile with only what differs from the shared one, or else from the defaults, in `team`; no
    `team` when nothing does."""
    known = whole_team(shared or {})["team"]
    team = {}
    for role, entry in (profile.get("team") or {}).items():
        own = {k: v for k, v in entry.items() if v != known.get(role, {}).get(k)}
        if own:
            team[role] = own
    rest = {k: v for k, v in profile.items() if k != "team"}
    return dict(rest, team=team) if team else rest


KINDS = {dict: "a group of settings in {}", list: "a list in []", str: "a text in quotes"}


def problems(p):
    out = ["%s must be %s" % (key, KINDS[type(value)]) for key, value in defaults({}).items()
           if type(value) in KINDS and p.get(key) is not None and not isinstance(p[key], type(value))]
    out += ["team.%s must be {\"name\": ..., \"icon\": ...}" % role for role, entry in (p.get("team") or {}).items()
            if not isinstance(entry, dict)] if isinstance(p.get("team"), dict) else []
    out += ["verify entry must be {\"name\": ..., \"cwd\": ..., \"run\": ...}, not " + json.dumps(entry, ensure_ascii=False)
            for entry in p.get("verify") or [] if not isinstance(entry, dict)] if isinstance(p.get("verify"), list) else []
    if out:
        return out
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
    if (p.get("commit") or {}).get("body") not in (None, "useful", "never"):
        out.append("commit.body must be useful or never")
    if (p.get("pr") or {}).get("draft") not in (None, True, False, "keep"):
        out.append('pr.draft must be true, false or "keep"')
    serve = p.get("serve")
    if serve is not None and not (isinstance(serve, dict) and serve.get("run") and serve.get("url")):
        out.append('serve must be {"cwd": ..., "run": ..., "url": ...} or null')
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
    if p.get("language") is not None and not (isinstance(p["language"], str) and p["language"].strip()):
        out.append('language must be a code such as "en" or "zh-Hant", or null')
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
    for key in ("deploy", "paid_calls"):
        if p.get(key) not in (None, "ask", "allowed", "never"):
            out.append(key + " must be ask, allowed or never")
    if p.get("icons") not in (None, "emoji", "ascii"):
        out.append("icons must be emoji or ascii")
    return out


SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
INTERPRETERS = SHELLS | {"python", "node", "ruby", "perl", "php"}
# What takes something away, and what runs any command it is given.
NEVER = {"rm", "rmdir", "unlink", "shred", "mv", "dd", "truncate", "rimraf", "del-cli", "--delete", "-delete", "prune", "destroy", "delete",
         "down", "sudo", "doas", "su", "eval", "exec", "env", "xargs", "busybox"}
# What starts the program named after it, alone or with a word of its own.
LAUNCHERS = {"npx", "bunx", "uvx", "uv run", "poetry run", "pipenv run", "pdm run", "hatch run", "bundle exec", "pnpm exec", "pnpm dlx",
             "npm exec", "yarn exec", "yarn dlx", "composer exec"}
# More words only choose what these check, and how: a run may ask them for a single test.
CHECKERS = {"pytest", "py.test", "unittest", "tox", "nox", "jest", "vitest", "mocha", "ava", "playwright", "cypress", "eslint", "stylelint",
            "prettier", "biome", "tsc", "vue-tsc", "mypy", "pyright", "ruff", "flake8", "pylint", "rspec", "rubocop", "phpunit", "phpstan",
            "pest", "ctest", "shellcheck", "golangci-lint"}
CHECKING = re.compile(r"(npm|pnpm|yarn|bun) (test|run [\w@][\w@:./-]*)|(go|cargo|dotnet|swift|deno|flutter|dart|composer) (test|vet|clippy|check|lint)")


def program(word):
    """rm for /bin/rm, python for python3.11."""
    return re.sub(r"(?<=[a-z])[\d.]+$", "", word.rsplit("/", 1)[-1].lower())


def reads_its_orders(name, args):
    """Whether a shell or an interpreter is not told in its arguments which file or module to run."""
    if name == "node" and "--test" in args and not any(re.match(r"-(e|p|r|i|-eval|-print|-require|-import)", a) for a in args):
        return False
    for n, arg in enumerate(args):
        if arg == "-m":
            return name != "python" or not args[n + 1:]
        if arg.startswith("<") or re.match(r"-\w*[csi]|-$" if name in SHELLS else r"-\w*[cepri]$|-$|--(eval|print|require|import|run)", arg):
            return True
        if not arg.startswith("-"):
            return n > 0 and not re.search(r"[./]", arg)  # after an option it may be its value: -o pipefail
    return True


def rule_end(part):
    """How the allow rule of one command ends: ":*" lets more words follow, "" lets it run as it is written.
    None: no rule. It takes something away or runs whatever it is handed, so a person says yes each time."""
    try:
        words = shlex.split(part)
    except ValueError:
        return None
    if not words or words[0].startswith("$"):
        return None
    if re.search(r"\$\(|`", part) and (NEVER | INTERPRETERS) & {program(w) for w in re.findall(r"[\w./-]+", part)}:
        return None
    starts = 0
    while words:
        starts = next((n for n in (1, 2) if " ".join([program(words[0])] + words[1:n]) in LAUNCHERS), 0)
        if not starts:
            break
        words = words[starts:]
        while words and words[0].startswith("-"):
            words = words[1:]
    if not words:
        return None  # a launcher alone
    name, args = program(words[0]), words[1:]
    if name in CHECKERS or CHECKING.match(" ".join([name] + args)):
        return ":*"
    if name == "git" or name in INTERPRETERS and reads_its_orders(name, args):
        return None  # what a run needs of git has rules of its own
    if name == "python" and "-m" in args and args[args.index("-m") + 1] in CHECKERS:
        return ":*"
    words = " ".join(words).split()  # also what stands in quotes, for another machine or container
    for n, word in enumerate(words):
        if program(word) in NEVER or n and program(word) in INTERPRETERS and reads_its_orders(program(word), words[n + 1:]):
            return None
    return ""


def check_rules(run):
    """An allow rule for each command in a check, for Claude Code looks at them one by one. It reaches no
    further than the check, but for the arguments of what only checks."""
    out = []
    for ways in split(run) or []:
        end = None if READ_ONLY.match(ways[-1]) or program(ways[-1].split()[0]) == "find" else rule_end(ways[-1])
        out += [] if end is None else ["Bash(%s%s)" % (way, end) for way in ways]
    return out


def permission_rules(p, plugin_scripts):
    """The narrowest rules that let a run go without a click: the task worktrees as a working
    folder, reads, commits, pushes to the task branches only, the pull request commands, the
    plugin's own scripts and the profile's verify commands. Nothing that merges or throws work away:
    no stash (every worktree of the clone shares one), no restore, and no `gh api`, whose pattern would
    also match a call that writes."""
    allow = ["Bash(git %s:*)" % c for c in (
        "status", "diff", "log", "show", "fetch", "rev-parse", "branch --show-current",
        "worktree list", "add", "commit", "ls-remote", "ls-files", "check-ref-format", "merge-tree --write-tree")]
    base = p.get("base_branch") or "main"
    # Not every rebase: --exec runs any command.
    allow += ["Bash(git rebase %s)" % form for form in ("-q origin/" + base, "origin/" + base, "--continue", "--abort")]
    for prefix in branch_prefixes(p):
        for form in ("git push -q -u origin HEAD:", "git push -q origin HEAD:",
                     "git push -q --force-with-lease origin HEAD:"):
            # "*" and not ":*": the latter only matches at a word boundary, never inside a name.
            allow.append("Bash(%s%s*)" % (form, prefix))
    allow += ["Bash(gh pr %s:*)" % c for c in ("view", "list", "checks", "diff", "create", "ready", "comment", "edit")]
    allow += ["Bash(gh issue view:*)", "Bash(gh issue list:*)", "Bash(gh run view:*)", "Bash(gh run list:*)", "Bash(gh repo view:*)", "Bash(gh auth status:*)"]
    allow.append("Bash(mkdir -p %s/runs/*)" % (p.get("output_dir") or ".autopilot").strip("/"))
    # An installed plugin lives in a folder per version; the rule must outlive an update.
    scripts = re.sub(r"(/plugins/cache/[^/]+/[^/]+)/[^/]+/scripts$", r"\1/*/scripts", str(plugin_scripts))
    allow.append("Bash(sh %s/run *)" % scripts)
    allow += ["Skill(autopilot:status)", "Skill(autopilot:merge)"]  # the merge itself still asks
    allow.append("Read(/%s/**)" % scripts.rsplit("/", 1)[0])  # the rules and templates
    for group in p.get("verify") or []:
        if group.get("run"):
            allow += [rule for rule in check_rules(group["run"]) if rule not in allow]
    for run in ((p.get("ci") or {}).get("command"), (p.get("serve") or {}).get("run")):
        if run:
            allow += [rule for rule in check_rules(run) if rule not in allow]
    folder = str(Path(p.get("worktree_dir") or "~/autopilot-worktrees").expanduser())
    allow.append("Edit(/%s/**)" % folder)  # "//" starts an absolute path; covers new files too
    env = {}
    pct = (p.get("token_saver") or {}).get("compact_at_percent", 0)
    if pct:
        env[SAVER] = str(pct)
    # A push that also names the base branch, has anything after its target or forces one asks,
    # whatever the rules above allow.
    ask = ["Bash(git push *:%s*)" % base, "Bash(git push * HEAD* *)", "Bash(git push * +*)"]
    return {"additionalDirectories": [folder], "allow": allow, "ask": ask, "env": env}


SAVER = "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE"
# What releases up to 0.3.2 gave and is not wanted any more: they kept no record of it.
EARLIER = ("Bash(git rebase:*)", "Bash(git stash:*)", "Bash(git restore:*)")


def record_of(root):
    """Where --apply keeps what it added, so that it takes back its own and nothing a person wrote."""
    return common_dir(root) / "autopilot" / "permissions.json"


def given(root, settings, wanted=()):
    """What --apply added: by its record, or before there was one, where the settings hold a rule of ours.
    `env` has the value it wrote and the one that was there before."""
    record = record_of(root)
    if record.is_file():
        try:
            return json.loads(record.read_text(encoding="utf-8"))
        except ValueError:
            return {}
    allow = (settings.get("permissions") or {}).get("allow") or []
    # Releases before 0.2.5 wrote rules that never matched.
    oldest = [rule for rule in allow if re.match(r"Bash\(python3 \S*/scripts/:\*\)$", rule)]
    if not oldest and not has_ours(allow):
        return {}
    pushes = [rule[:-2] + ":*)" for rule in wanted if rule.startswith("Bash(git push ")]
    return {"allow": [*EARLIER, *oldest, *pushes], "env": {SAVER: {"value": "50", "before": None}}}


def apply_permissions(rules, root):
    """Merge the rules into the local settings; the file, how many are new, and which old ones went."""
    path = root / ".claude" / "settings.local.json"
    data = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8").strip() or "{}")
        except ValueError as e:
            raise SystemExit("%s is not valid JSON (%s); nothing was changed. Fix the file (JSON "
                             "takes no comments or trailing commas), then run this again" % (path, e))
    perms = data["permissions"] = data.get("permissions") or {}
    ours = given(root, data, rules["allow"])
    added, gone = 0, []
    for key in ("additionalDirectories", "allow", "ask"):
        # What this added earlier and no longer wants goes; what was there before stays.
        mine = [rule for rule in ours.get(key) or [] if rule in rules[key]]
        old = [rule for rule in perms.get(key) or [] if rule not in rules[key] and rule in (ours.get(key) or [])]
        current = perms[key] = [rule for rule in perms.get(key) or [] if rule not in old]
        gone += old
        for rule in rules[key]:
            if rule not in current:
                current.append(rule)
                mine += [rule] if rule not in mine else []
                added += 1
        ours[key] = mine
    wrote = ours.setdefault("env", {})
    for key, value in rules.get("env", {}).items():
        now, last = data.setdefault("env", {}).get(key), wrote.get(key) or {}
        if now != value:
            wrote[key] = {"value": value, "before": last["before"] if last and now == last["value"] else now}
            data["env"][key] = value
            added += 1
        elif last and last["value"] != value:
            del wrote[key]  # the user set the same since
    # Claude Code drops a working folder that does not exist when a session starts.
    for folder in rules["additionalDirectories"]:
        Path(folder).mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_json(record_of(root), ours)
    # Personal permissions never go into the repository. A file that is tracked is never "ignored".
    ignored = subprocess.run(["git", "check-ignore", "-q", "--no-index", str(path)], cwd=root).returncode == 0
    if not ignored:
        exclude = common_dir(root) / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("\n/.claude/settings.local.json\n")
    return path, added, gone


def follow(before, after, root):
    """The user allowed their tests at init: a command that joins `verify` later gets its rule, one that left loses it.
    Whatever else they changed in their settings since stays as they left it. The rules that are new."""
    path = root / ".claude" / "settings.local.json"
    if not before or not path.is_file() or not (read_json(record_of(root)) or {}).get("allow"):
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8").strip() or "{}")
    except ValueError:
        return []
    here = data.get("permissions") or {}
    new = [rule for rule in after["allow"] if rule not in before["allow"]]
    if new or set(before["allow"]) - set(after["allow"]):
        apply_permissions({key: [r for r in after[key] if r in (here.get(key) or []) or r in new]
                           for key in ("additionalDirectories", "allow", "ask")}, root)
    return new


def drop_saver(profile, root):
    """Turned off: put back what the local settings held before our value; one the user set since stays."""
    path = root / ".claude" / "settings.local.json"
    if (profile.get("token_saver") or {}).get("compact_at_percent", 0) or not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8").strip() or "{}")
    except ValueError:
        return  # permissions --apply says what is wrong with it
    ours = given(root, data)
    wrote = (ours.get("env") or {}).pop(SAVER, None)
    if wrote and (data.get("env") or {}).get(SAVER) == wrote["value"]:
        data["env"][SAVER] = wrote["before"]
        if wrote["before"] is None:
            del data["env"][SAVER]
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if record_of(root).is_file():
        write_json(record_of(root), ours)


def exclude_runs(profile, root):
    """Keep the run folders out of git exactly while the profile says so."""
    line = "/%s/runs/" % (profile.get("output_dir") or ".autopilot").strip("/")
    path = common_dir(root) / "info" / "exclude"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    wanted = [x for x in lines if x != line] + ([] if profile.get("commit_artifacts", True) else [line])
    if wanted != lines:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(wanted) + "\n", encoding="utf-8")


def excluded(root):
    """What stands in .git/info/exclude because of autopilot: said each time, for nobody looks there."""
    runs = "/%s/runs/" % ((load_profile(required=False) or {}).get("output_dir") or ".autopilot").strip("/")
    path = common_dir(root) / "info" / "exclude"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    mine = [x for x in (runs, "/.claude/settings.local.json") if x in lines]
    return "git leaves these alone on this computer, by a line each in %s: %s" % (path, ", ".join(mine)) if mine else ""


def without_ours(root):
    """The local settings without what --apply added, and what that was; (None, []) when nothing was."""
    path = root / ".claude" / "settings.local.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8").strip() or "{}")
    except (OSError, ValueError):
        return None, []
    ours, gone = given(root, data), []
    perms = data.get("permissions") or {}
    for key in ("additionalDirectories", "allow", "ask"):
        mine = [rule for rule in perms.get(key) or [] if rule in (ours.get(key) or [])]
        gone += mine
        if mine:
            perms[key] = [rule for rule in perms[key] if rule not in mine]
        if not perms.get(key):
            perms.pop(key, None)
    for key, wrote in (ours.get("env") or {}).items():
        if (data.get("env") or {}).get(key) == wrote["value"]:
            gone.append(key)
            data["env"][key] = wrote["before"]
            if wrote["before"] is None:
                del data["env"][key]
    return {key: value for key, value in data.items() if key not in ("permissions", "env") or value}, gone


def remove(apply):
    """Take out of this clone what init and the runs put there; what may be the user's work is only named."""
    root = main_root()
    profile = load_profile(required=False) or {}
    folder = Path(profile.get("worktree_dir") or "~/%s-autopilot" % root.name).expanduser()
    if folder.is_dir() and any(f.name != ".DS_Store" and (f.is_file() or any(not x.is_dir() for x in f.rglob("*"))) for f in folder.iterdir()):
        raise SystemExit("%s still holds the folders of tasks (%s). Finish or drop those first: task.py list, then task.py finish "
                         "<slug>. Nothing was removed" % (folder, ", ".join(sorted(f.name for f in folder.iterdir()))))
    settings, gone = without_ours(root)
    state = common_dir(root) / "autopilot"
    exclude = common_dir(root) / "info" / "exclude"
    lines = exclude.read_text(encoding="utf-8").splitlines() if exclude.is_file() else []
    mine = ["/%s/runs/" % (profile.get("output_dir") or ".autopilot").strip("/")] + (
        ["/.claude/settings.local.json"] if settings == {} else [])
    found = (["%d entries in .claude/settings.local.json" % len(gone)] if gone else []) + (
        ["%s, with your answers and the records of runs" % state] if state.is_dir() else []) + (
        ["the empty folder %s" % folder] if folder.is_dir() else []) + (
        ["%d line(s) in %s" % (len([x for x in lines if x in mine]), exclude)] if set(lines) & set(mine) else [])
    prefixes = branch_prefixes(profile) if profile else []
    branches = git("for-each-ref", "--format=%(refname:short)", *["refs/%s%s*" % (where, p) for p in prefixes
                                                                    for where in ("heads/", "remotes/origin/")], cwd=root,
                   check=False).splitlines() if prefixes else []
    pictures = git("ls-remote", "origin", "refs/autopilot/pictures/*", cwd=root, check=False).split("\n") if profile else []
    tracked = git("ls-files", (profile.get("output_dir") or ".autopilot"), cwd=root, check=False).splitlines()
    if apply:
        if gone:
            path = root / ".claude" / "settings.local.json"
            if settings:
                path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            else:
                path.unlink()
                if not any(path.parent.iterdir()):
                    path.parent.rmdir()
        if set(lines) & set(mine):
            exclude.write_text("".join(x + "\n" for x in lines if x not in mine), encoding="utf-8")
        shutil.rmtree(state, ignore_errors=True)
        if folder.is_dir():
            shutil.rmtree(folder)  # looked at above: nothing is in it
    print(("removed:" if apply else "would remove:") if found else "nothing of autopilot is in this clone")
    print("\n".join("- " + x for x in found))
    stays = (["branches: " + ", ".join(branches)] if branches else []) + (
        ["the pictures that pull requests show, on GitHub: " + ", ".join(x.split("\t")[1] for x in pictures)] if any(pictures) else []) + (
        ["%d committed file(s) in %s/" % (len(tracked), profile.get("output_dir") or ".autopilot")] if tracked else []) + [
        "uv, which other programs may use, and its folders ~/.cache/uv and ~/.config/uv",
        "after the plugin is uninstalled: ~/.claude/plugins/cache/autopilot-bright, which Claude Code leaves there",
        *(["the git name and address set for this repository only"] if git("config", "--local", "user.email", cwd=root, check=False) else []), "where init made them: the repository on GitHub, the .gitignore", "the sign-in to GitHub (gh auth logout ends it)"]
    print("stays, and is yours to delete:\n" + "\n".join("- " + x for x in stays))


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


def fill(profile, known, only=None, path=""):
    """Add the settings a saved profile does not have yet, with their recommended values; their names."""
    added = []
    for key, value in known.items():
        name = path + key
        if only and not (only + ".").startswith(name + ".") and not name.startswith(only + "."):
            continue
        if key not in profile:
            profile[key] = copy.deepcopy(value)
            added.append(name)
        elif isinstance(value, dict) and isinstance(profile[key], dict):
            added += fill(profile[key], value, only, name + ".")
    return added


def write_profile(source, scope, changes):
    """Save the profile of a scope; says what was added on the way."""
    paths = profile_paths()
    team = read_profile(paths["shared"])
    earlier = (team or {}).pop("user", None)  # of 0.3.2 and before: nobody's own, see user_name()
    (team or {}).pop("language", None)
    beside = scope == "local" and team is not None
    scan = common_dir() / "autopilot" / "scan.json"
    known = from_scan() if scan.exists() else defaults({})
    added = []
    if source == "stdin":
        profile = json.load(sys.stdin)
    elif source == "defaults":
        profile = from_scan()
    else:
        effective = load_profile()
        profile = dict(whole_team(team if scope == "shared" and team is not None else effective), user=effective["user"],
                       language=effective["language"])
        if not beside:  # what the team does not have yet is not this machine's to decide
            added = fill(profile, known)
    profile.pop("_scopes", None)
    for change in changes:
        fill(profile, known, only=change.partition("=")[0])
        assign(profile, change)
    if profile.get("verify") and "No tests yet" in str(profile.get("notes") or ""):
        # What init writes until the first flight has added a test.
        profile["notes"] = re.sub(r"\s*No tests yet:[^.]*\.", "", profile["notes"]).strip()
    found = problems(profile)
    if found:
        raise SystemExit("profile not saved:\n- " + "\n- ".join(found))
    before = read_profile(paths["local"]) or {}
    language = profile.pop("language", None)
    if language is None and not any(change.startswith("language=") for change in changes):
        language = before.get("language")
    user = profile.pop("user", None)
    if source == "profile" and user == effective["user"]:
        user = None  # nobody chose it just now
    if scope == "shared":
        mine = before
        if team is None and source != "profile":
            mine = {}  # new answers for everyone: the ones this machine had before would hide them
        team = chosen_team(profile)
        in_use = earlier and has_branches(None, dict(profile, user=earlier))
        path = save_profile(dict(team, user=earlier) if in_use else team, "shared")
    else:
        mine = profile
    is_chosen = source == "stdin" or any(change.startswith("user=") for change in changes)
    user = user if is_chosen and user else before.get("user") or user
    mine = dict(mine, user=user) if user else mine
    mine = {key: value for key, value in dict(mine, language=language).items() if key != "language" or value}
    mine = chosen_team(mine, team)
    if team is not None:
        mine = {key: value for key, value in mine.items() if key == "user" or key not in team or team[key] != value}
    if scope == "local":
        path = save_profile(mine, "local")
    else:
        save_profile(mine, "local")
    return path, added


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
    rm = sub.add_parser("remove")
    rm.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if args.cmd == "defaults":
        emit(from_scan(args.scan))
    elif args.cmd == "write":
        scripts, old = str(Path(__file__).resolve().parent), load_profile(required=False)
        before = permission_rules(old, scripts) if old else None
        path, added = write_profile(args.source, args.scope, args.set)
        new = follow(before, permission_rules(load_profile(), scripts), main_root())
        exclude_runs(load_profile(), main_root())
        drop_saver(load_profile(), main_root())
        print("saved %s profile: %s" % (args.scope, path))
        if new:
            print("allowed without a click, as the user agreed at init for their tests: " + ", ".join(new))
        if added:
            print("new settings, with their recommended values: " + ", ".join(added))
        print(excluded(main_root()) or "nothing stands in .git/info/exclude")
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
            drop_saver(profile, main_root())
            path, added, gone = apply_permissions(rules, main_root())
            print("%d new entries in %s, which now holds what autopilot needs: %d commands and files allowed, %d kinds of push "
                  "that always ask, %d folder to work in%s" % (added, path, len(rules["allow"]), len(rules["ask"]), len(rules[
                      "additionalDirectories"]), ", " + ", ".join(rules["env"]) if rules.get("env") else ""))
            print(excluded(main_root()) or "nothing stands in .git/info/exclude")
            if gone:
                print("took back what autopilot added earlier and needs no longer: " + ", ".join(gone))
        else:
            emit(rules)
    elif args.cmd == "remove":
        remove(args.apply)
    elif args.cmd == "validate":
        found = problems(load_profile())
        print("\n".join(found) if found else "profile ok")
        sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
