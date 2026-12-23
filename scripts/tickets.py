"""A run's records: its state, decisions, epics and stories, as plain files in the branch.

    sh run tickets.py new --slug S --mode quick|full|fix --request TEXT [--branch B --base X]
                                               [--language zh-Hant]  the language the user writes in
    sh run tickets.py stage [--run S] NAME --next "THE NEXT STEP" [--note TEXT] [--pr N]
                                               [--asked]  with `stopped`: the user asked for it
    sh run tickets.py decide [--run S] --by ROLE --text DECISION [--why W] [--instead A] [--review]
                                               [--replaces D-2]  that one needs no confirming any more
    sh run tickets.py confirm [--run S]        the decisions that wait for the user, in full; every run of this session
    sh run tickets.py confirm [--run S] D-1,D-3|all    the user agreed with them: they wait no more
    sh run tickets.py allow [--run S] --text WHAT [--limit HOW MUCH]   the user's yes to what is theirs to allow
    sh run tickets.py add [--run S] epic|story --title T [--epic E01] [--depends E01-S01,...]
    sh run tickets.py mark [--run S] ID draft|ready|in-progress|review|done|blocked|skipped [--note N]
    sh run tickets.py next [--run S]          the first ready story whose dependencies are done;
                                               or "none", and what the rest waits for
    sh run tickets.py show [--run S]          state, stories and counts, as JSON
    sh run tickets.py runs                    every run in this checkout
    sh run tickets.py route --stop "fix-12=Total is wrong" ... [--language L]   the bugs ahead
    sh run tickets.py land                    the whole route is dealt with

Text goes in on stdin, where the shell leaves `, $ and quotes alone: --stdin, then one `key: value`
per text option of that command. A value runs on until the next key. With --text-file PATH the same lines come from a
file: Claude Code asks a person about any command in which a quote follows a `{`, whatever the rules allow.

    sh run tickets.py decide --by pm --review --stdin <<'END_OF_TEXT'
    text: Show `$0` as "free"
    why: ...
    instead: ...
    END_OF_TEXT

Files live in <output_dir>/runs/<slug>/ of the current checkout (the task worktree), so they
travel with the pull request: run.json, decisions.md, prd.md, epics/, stories/.
--run may be left out: the run made on the current branch is meant.

While a run is open it has a marker in the clone's git directory (autopilot/active/<slug>.json):
the plugin's Stop hook keeps the session that works on the run going until the run is done or
stopped, and its SessionStart hook tells the session where it was after a compaction or when it is
resumed. A command that changes the run from another session hands the run, and the flight strip,
to that session. Stages done and stopped remove the marker.
"""

import argparse
import datetime
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402
from common import (TEAM, common_dir, current_branch, emit, load_profile, main_root, member, read_json,  # noqa: E402
                    repo_root, run_of_branch, slug, write_json)

STATUSES = ("draft", "ready", "in-progress", "review", "done", "blocked", "skipped")
STAGES = ("setup", "prd", "design", "plan", "api-gate", "build", "review", "verify", "pr", "ci", "done",
          "triage", "fix", "change", "stopped")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def runs_dir():
    profile = load_profile(required=False) or {}
    return repo_root() / profile.get("output_dir", ".autopilot") / "runs"


def run_dir(name):
    base = runs_dir()
    if name:
        path = base / slug(name)
        if not (path / "run.json").is_file():
            raise SystemExit("no run %s in %s" % (path.name, base))
        return path
    found = run_of_branch(base, current_branch())
    if not found:
        slugs = sorted(p.parent.name for p in base.glob("*/run.json"))
        raise SystemExit("no run was made on this branch; name the run with --run (%s)"
                         % (", ".join(slugs) or "there is none here"))
    return found


def working_on(name):
    """The run a command changes; looking at one (show, next) takes nothing over."""
    path = run_dir(name)
    marker = marker_path(path.name)
    if marker.is_file() and read_json(marker) is None:
        update_marker(load(path), path)  # damaged: the run's own record knows it all
    take_over(path.name)
    return path


def load(path):
    state = read_json(path / "run.json")
    if state is None:
        raise SystemExit("the record %s is damaged. Bring back the last one that was committed: git -C %s checkout "
                         "HEAD -- run.json" % (path / "run.json", shlex.quote(str(path))))
    return state


def save(path, state):
    state["updated_at"] = now()
    write_json(path / "run.json", state)


def marker_path(name):
    return common_dir() / "autopilot" / "active" / ("%s.json" % name)


def update_marker(state, path):
    """Keep the active-run marker in step with the run; remove it when the run ends."""
    marker = marker_path(state["slug"])
    if state["stage"] in ("done", "stopped"):
        if marker.exists():
            marker.unlink()
        return
    data = read_json(marker) or {}
    if (data.get("stage"), data.get("next")) != (state["stage"], state.get("next", "")):
        data["blocks"] = 0  # progress: the stop gate starts counting again
    data.update({"slug": state["slug"], "mode": state["mode"], "stage": state["stage"],
                 "next": state.get("next", ""), "run": str(path), "worktree": str(repo_root(path)),
                 "updated_at": now()})
    data["allowed"] = [a["text"] for a in state.get("allowed") or []]
    data.setdefault("session", None)
    data.setdefault("blocks", 0)
    write_json(marker, data)
    take_over(state["slug"])


def take_over(name):
    """The session that works on an open run conducts it from now on, whoever did before."""
    marker, session = marker_path(name), os.environ.get("CLAUDE_CODE_SESSION_ID")
    data = read_json(marker)
    if not session or data is None:
        return
    before = data.get("session")
    if before == session:
        return
    data.update(session=session, blocks=0)
    write_json(marker, data)
    if before:
        flight.adopt(before, name)


def end(name):
    """Its folder is gone: a run that nobody ended is over, for the Stop hook and the strip too."""
    marker = marker_path(name)
    if marker.is_file():
        data = read_json(marker) or {}
        marker.unlink()
        flight.leave(data.get("session"), name)


def show_flight(state, path, is_new=False):
    """Keep the strip above the status line in step with the run."""
    stories = [i for i in items(path) if i["kind"] == "story"]
    flight.touch(state, stories, len(to_confirm(path)), is_new)


ROW = re.compile(r"^\| (D-\d+) .*\| \*\*yes\*\* \|$", re.M)
SUPERSEDES = re.compile(r"\b(?:supersedes|replaces)((?:[ ,]+(?:and )?D-\d+)+)", re.I)
AGREED = "Agreed with "  # a row of its own: what is in the log already is never changed
CONFIRMED = re.compile(r"^\| D-\d+ \| User \| %s([D\d, -]+) \|" % AGREED, re.M)


def to_confirm(path):
    """The decisions that still wait for a person, by their numbers: marked for review, and neither replaced nor
    confirmed since."""
    log = path / "decisions.md"
    text = log.read_text(encoding="utf-8") if log.is_file() else ""
    settled = {d for pattern in (SUPERSEDES, CONFIRMED) for m in pattern.finditer(text) for d in re.findall(r"D-\d+", m.group(1))}
    return [d for d in ROW.findall(text) if d not in settled]


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "item"


def front(path):
    """The key: value header between --- lines, and the body."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2)


def write_front(path, meta, body):
    head = "\n".join("%s: %s" % (k, v) for k, v in meta.items())
    path.write_text("---\n%s\n---\n%s" % (head, body), encoding="utf-8")


def items(path):
    out = []
    for kind in ("epics", "stories"):
        for f in sorted((path / kind).glob("*.md")):
            meta, _ = front(f)
            meta["file"] = str(f.relative_to(path))
            meta["kind"] = kind[:-1] if kind == "epics" else "story"
            out.append(meta)
    return out


DECISIONS = ("# Decisions\n\nEvery call the team made without asking. **Review** marks the ones a "
             "person should confirm.\n\n| ID | By | Decision | Why | Instead of | Review |\n"
             "|---|---|---|---|---|---|\n")


def furnish(path):
    """The folders and files every run has. Git keeps no empty folder, and never the scratch space."""
    for name in ("epics", "stories", "tmp"):
        (path / name).mkdir(parents=True, exist_ok=True)
    (path / "tmp" / ".gitignore").write_text("*\n", encoding="utf-8")
    if not (path / "decisions.md").is_file():
        (path / "decisions.md").write_text(DECISIONS, encoding="utf-8")


def take_up(path):
    """Go on with a run that is there already, from task.py start. An open one keeps its stage; one that
    was over is a change now. Returns its state, or None when there is no run."""
    if not (path / "run.json").is_file():
        return None
    state = load(path)
    marker = marker_path(state["slug"])
    is_open = marker.is_file()
    furnish(path)
    # What was committed last says little about a run that has its pull request: nothing is committed after CI.
    if state["stage"] in ("done", "stopped") or (not is_open and (state.get("pr") or state["stage"] in ("pr", "ci"))):
        before = next((h["stage"] for h in reversed(state["history"]) if h["stage"] not in ("done", "stopped")), "setup")
        state["history"].append({"at": now(), "stage": "change", "note": "taken up again"})
        state["next"] = ("Taken up again: it was at stage %s%s. Do what the user asks for now, or go on from there."
                         % (before, " (%s)" % state["next"].rstrip(".") if state.get("next") else ""))
        state["stage"] = "change"
        save(path, state)
    update_marker(state, path)
    show_flight(state, path, is_new=not is_open)
    return state


def cmd_new(a):
    a.slug = slug(a.slug)
    path = runs_dir() / a.slug
    if a.branch and a.branch != current_branch():
        raise SystemExit("this is %s, on branch %s, and the run belongs on %s. First, as a command of its own, cd into "
                         "the folder task.py start printed; in a subagent, stop and report this"
                         % (repo_root(), current_branch() or "none", a.branch))
    if (path / "run.json").exists():
        raise SystemExit("run %s exists already: go on from what tickets.py show says. When it is over, task.py start "
                         "%s takes it up again" % (a.slug, a.slug))
    furnish(path)
    state = {"slug": a.slug, "mode": a.mode, "request": a.request, "branch": a.branch or current_branch(),
             "base": a.base, "language": a.language, "stage": "setup", "pr": None, "started_at": now(),
             "next": "Read the repository rules and start the first stage.",
             "history": [{"at": now(), "stage": "setup", "note": "run started"}]}
    save(path, state)
    update_marker(state, path)
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    before = common_dir() / "autopilot" / "early" / (slug(session or "none") + ".json")
    if before.is_file():  # what asked for a click before there was a run
        marker = marker_path(a.slug)
        write_json(marker, dict(read_json(marker) or {}, clicks=(read_json(before) or {}).get("clicks") or []))
        before.unlink()
    (path / "request.md").write_text("# Request\n\n%s\n" % a.request, encoding="utf-8")
    show_flight(state, path, is_new=True)
    print(path)


def cmd_stage(a):
    if a.name not in STAGES:
        raise SystemExit("stage must be one of " + ", ".join(STAGES))
    if a.name not in ("done", "stopped") and not a.next:
        raise SystemExit("say what comes next: --next, or a line `next: ...` with --stdin")
    path = working_on(a.run)  # before the marker goes, when this stage ends the run
    state = load(path)
    state["stage"] = a.name
    if a.next or a.name not in ("done", "stopped"):
        state["next"] = a.next  # a run that ends keeps the last one: it may be taken up again
    state["history"].append(dict({"at": now(), "stage": a.name, "note": a.note or ""}, **({"asked": True} if a.asked else {})))
    if a.pr:
        state["pr"] = a.pr
    clicks = (read_json(marker_path(state["slug"])) or {}).get("clicks") or []
    if clicks:
        state["clicks"] = clicks
    save(path, state)
    update_marker(state, path)
    show_flight(state, path)
    print("%s -> %s" % (state["slug"], a.name))
    if clicks and a.name in ("done", "stopped"):
        print("Claude Code asked for a click %d time(s) in this run. The run stood still each time until somebody answered. "
              "Say so in the report, with when and what for, and that /autopilot:doctor looks into it:\n- %s" % (len(clicks), "\n- ".join(clicks[-10:])))
    if a.name in ("done", "stopped"):
        waits = to_confirm(path)
        print("Decisions that wait for the user, all of them and no others in the report: %s" % ", ".join(waits) if waits else
              "No decision waits for the user: the report has no list of decisions to look at")
    if a.name == "stopped":
        print("When the user answers what it waits for, that is no new conversation: task.py start %s takes the run up "
              "again, then go on in it." % state["slug"])


def one_line(text):
    return " ".join((text or "").split())


def cell(text):
    return one_line(text).replace("|", "\\|")


def log_decision(path, who, text, why, instead, review, replaces=()):
    n = add_row(path, who, text, why, instead, review, replaces)
    show_flight(load(path), path)
    print("D-%d" % n)


def add_row(path, who, text, why, instead, review, replaces=()):
    log = path / "decisions.md"
    text = one_line(text) + (" (replaces %s)" % ", ".join(replaces) if replaces else "")
    n = len(re.findall(r"^\| D-\d+ ", log.read_text(encoding="utf-8"), re.M)) + 1
    with open(log, "a", encoding="utf-8") as f:
        f.write("| D-%d | %s | %s | %s | %s | %s |\n" % (
            n, who, cell(text), cell(why), cell(instead), "**yes**" if review else "no"))
    return n


def cmd_decide(a):
    path = working_on(a.run)
    if a.by not in TEAM:
        raise SystemExit("--by must be a role: " + ", ".join(TEAM))
    known = re.findall(r"^\| (D-\d+) ", (path / "decisions.md").read_text(encoding="utf-8"), re.M)
    replaces = ids(a.replaces.upper())
    if [d for d in replaces if d not in known]:
        raise SystemExit("--replaces takes decisions that are there (%s), not %s" % (", ".join(known) or "none yet", a.replaces))
    log_decision(path, member(load_profile(required=False), a.by), a.text, a.why, a.instead, a.review, replaces)


def records_of(name):
    """Where a run's records are now, from any folder of the clone: in its worktree while it is open, else what this
    machine kept. None when only its pull request has them."""
    from task import run_folders, worktree_dir
    profile, root = load_profile(), main_root()
    marker = read_json(marker_path(name)) or {}
    places = (Path(marker.get("run") or "/nowhere"), *run_folders(profile, root, worktree_dir(profile, root) / name, name))
    return next((p for p in places if (p / "decisions.md").is_file()), None)


def asked_about(name):
    """The runs a word about decisions is about: the named one; else those the strip of this session counts; else the
    one of this branch; else every open one."""
    if name:
        return [slug(name)]
    here = run_of_branch(runs_dir(), current_branch())
    return flight.counted() or ([here.name] if here else sorted(f.stem for f in marker_path("x").parent.glob("*.json")))


def cmd_confirm(a):
    """Lists or settles. It takes no run over: the user may say it in another window, and after the end."""
    found = {name: records_of(name) for name in asked_about(a.run)}
    if a.run and not any(found.values()):
        raise SystemExit("this machine has no records of a run %s: its pull request lists the decisions. Nothing counts them any "
                         "more; what the user wants otherwise is a change of that pull request" % slug(a.run))
    waits = {name: to_confirm(path) for name, path in found.items() if path}
    if not a.run and not any(waits.values()):
        kept = sorted(f.parent.name for f in (common_dir() / "autopilot" / "runs").glob("*/decisions.md") if to_confirm(f.parent))
        print("No decision waits for the user" + (
            " in a run that is open. In a run that is over: %s. When they mean that one, name it with --run" % ", ".join(kept) if kept else ""))
        return
    if not a.ids:
        for name, open_ids in waits.items():
            for row in re.findall(r"^\| (D-\d+) \| (.*) \|$", (found[name] / "decisions.md").read_text(encoding="utf-8"), re.M):
                if row[0] in open_ids:
                    by, text, why, instead, _ = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row[1])]
                    print("%s of run %s, by %s\n  decided: %s\n  why: %s\n  instead of: %s" % (
                        row[0], name, by, text, why or "-", instead or "-"))
        print("Nothing stands still for them, and the user need not answer. When they agree, record it: tickets.py confirm --run <slug> "
              "<ids, or all>" if any(waits.values()) else "No decision waits for the user")
        return
    is_all = a.ids.lower() == "all"
    if not is_all and len([w for w in waits.values() if w]) > 1:
        raise SystemExit("several runs have decisions that wait (%s): name the run with --run" % ", ".join(n for n, w in waits.items() if w))
    asked = ["D-" + re.sub(r"^D-?", "", i.upper()) for i in ids(a.ids)]
    for name, open_ids in waits.items():
        known = re.findall(r"^\| (D-\d+) ", (found[name] / "decisions.md").read_text(encoding="utf-8"), re.M)
        if not is_all and (open_ids or len(waits) == 1) and [d for d in asked if d not in known]:
            raise SystemExit("confirm takes decisions that are there (%s), or all; not %s" % (", ".join(known) or "none yet", a.ids))
        agreed = [d for d in open_ids if is_all or d in asked]
        if agreed:
            add_row(found[name], "User", AGREED + ", ".join(agreed), "the user said so", "", False)
            flight.count(name, len(to_confirm(found[name])))
        left = to_confirm(found[name])
        print("%s: %s; %s" % (name, "confirmed " + ", ".join(agreed) if agreed else "none of these waited any more",
                              "still waiting: " + ", ".join(left) if left else "none is left"))


def cmd_allow(a):
    path = working_on(a.run)
    state = load(path)
    if state["stage"] in ("done", "stopped"):
        raise SystemExit("run %s is over. task.py start %s takes it up again; then record this and go on in it."
                         % (state["slug"], state["slug"]))
    text = one_line(a.text) + (" (limit: %s)" % one_line(a.limit) if a.limit else "")
    state.setdefault("allowed", []).append({"at": now(), "text": text})
    save(path, state)
    update_marker(state, path)
    log_decision(path, "User", "Allowed: " + text, "the user said yes", "", False)


def cmd_add(a):
    path = working_on(a.run)
    a.title = one_line(a.title)
    existing = items(path)
    if a.kind == "epic":
        n = sum(1 for i in existing if i["kind"] == "epic") + 1
        ident = "E%02d" % n
        f = path / "epics" / ("%s-%s.md" % (ident, slugify(a.title)))
        meta = {"id": ident, "title": a.title, "status": "draft"}
        body = "\n# %s %s\n\n## Goal\n\n## Requirements\n\n## Out of scope\n" % (ident, a.title)
    else:
        if not a.epic:
            raise SystemExit("a story needs --epic")
        depends = ids(a.depends)
        unknown = [d for d in depends if d not in [i["id"] for i in existing if i["kind"] == "story"]]
        if unknown:
            raise SystemExit("--depends takes stories that are there, such as E01-S01; not %s" % ", ".join(unknown))
        n = sum(1 for i in existing if i["kind"] == "story" and i.get("epic") == a.epic) + 1
        ident = "%s-S%02d" % (a.epic, n)
        f = path / "stories" / ("%s-%s.md" % (ident, slugify(a.title)))
        meta = {"id": ident, "title": a.title, "status": "draft", "epic": a.epic,
                "depends": ",".join(depends)}
        body = ("\n# %s %s\n\n## Story\n\n## Acceptance criteria\n\n## Follows\n\n"
                "<!-- the existing code this builds on, by path -->\n\n## Plan\n\n## Verification\n" % (ident, a.title))
    write_front(f, meta, body)
    show_flight(load(path), path)
    print(ident, f.relative_to(repo_root()))


def find_item(path, ident):
    for kind in ("epics", "stories"):
        for f in (path / kind).glob(ident + "-*.md"):
            return f
    raise SystemExit("no item " + ident)


def cmd_mark(a):
    path = working_on(a.run)
    if a.status not in STATUSES:
        raise SystemExit("status must be one of " + ", ".join(STATUSES))
    f = find_item(path, a.id)
    meta, body = front(f)
    meta["status"] = a.status
    if a.note:
        body = body.rstrip("\n") + "\n\n- %s %s: %s\n" % (now()[:16], a.status, one_line(a.note))
    write_front(f, meta, body)
    show_flight(load(path), path)
    print("%s %s" % (a.id, a.status))


def ids(text):
    return [i.strip() for i in (text or "").split(",") if i.strip()]


def cmd_next(a):
    path = run_dir(a.run)
    stories = [i for i in items(path) if i["kind"] == "story"]
    done = {s["id"] for s in stories if s["status"] in ("done", "skipped")}
    waiting = []
    for s in stories:
        missing = [d for d in ids(s.get("depends")) if d not in done]
        if s["status"] == "ready" and not missing:
            print(s["id"], s["file"])
            return
        if s["status"] in ("draft", "ready") and missing:
            waiting.append("%s waits for %s" % (s["id"], ", ".join(missing)))
    print("\n".join(["none"] + waiting))


def cmd_show(a):
    path = run_dir(a.run)
    state = load(path)
    all_items = items(path)
    counts = {}
    for i in all_items:
        if i["kind"] == "story":
            counts[i["status"]] = counts.get(i["status"], 0) + 1
    decisions = (path / "decisions.md").read_text(encoding="utf-8")
    state["items"] = all_items
    state["story_counts"] = counts
    state["decisions"] = len(re.findall(r"^\| D-\d+ ", decisions, re.M))
    state["decisions_for_review"] = len(to_confirm(path))
    state["to_confirm"] = to_confirm(path)
    state["folder"] = str(path)
    emit(state)


def cmd_runs(a):
    out = []
    for f in sorted(runs_dir().glob("*/run.json")):
        s = read_json(f)
        if s is None:
            continue
        out.append({k: s.get(k) for k in ("slug", "mode", "stage", "branch", "pr", "updated_at")})
    emit(out)


def cmd_route(a):
    stops = [s.split("=", 1) if "=" in s else [s, s] for s in a.stop]
    flight.route([(slug(i), n.strip()) for i, n in stops], a.language)
    print("%d stop(s)" % len(stops))


def cmd_land(a):
    flight.land()
    print("landed")


# The options of each command that carry text, and whether the command needs them.
TEXTS = {"new": {"request": True}, "stage": {"next": False, "note": False},
         "decide": {"text": True, "why": False, "instead": False},
         "allow": {"text": True, "limit": False}, "add": {"title": True},
         "mark": {"note": False}, "route": {"stop": True}}


def read_texts(a, given):
    """The `key: value` lines of --stdin or --text-file. A command with one text takes everything after its key, so a
    request stays whole; with several, a key that comes twice is refused rather than guessed."""
    keys = list(TEXTS[a.cmd])
    found, key = {}, None
    for line in given.decode("utf-8").rstrip("\n").split("\n"):
        m = re.match(r"(%s)[:：] ?" % "|".join(keys), line)
        if m and m.group(1) in found and len(keys) > 1:
            raise SystemExit("`%s:` starts two lines, and only one can be the key: put a space before the one that "
                             "belongs to a text" % m.group(1))
        if m and (m.group(1) == "stop" or m.group(1) not in found):
            key = m.group(1)
            found.setdefault(key, []).append([line[m.end():]])
        elif key:
            found[key][-1].append(line)
        elif line.strip():
            raise SystemExit("--stdin takes lines that start with one of: %s" % ", ".join(k + ":" for k in keys))
    for key, values in found.items():
        texts = ["\n".join(lines) for lines in values]
        setattr(a, key, texts if key == "stop" else texts[0])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("--slug", required=True)
    p.add_argument("--mode", choices=("quick", "full", "fix"), required=True)
    p.add_argument("--request")
    p.add_argument("--branch", default="")
    p.add_argument("--base", default="")
    p.add_argument("--language", default="")
    p = sub.add_parser("stage")
    p.add_argument("--run")
    p.add_argument("name")
    p.add_argument("--note")
    p.add_argument("--next")
    p.add_argument("--pr", type=int)
    p.add_argument("--asked", action="store_true", help="with `stopped`: the user asked to stop")
    p = sub.add_parser("decide")
    p.add_argument("--run")
    p.add_argument("--by", required=True)
    p.add_argument("--text")
    p.add_argument("--why", default="")
    p.add_argument("--instead", default="")
    p.add_argument("--review", action="store_true")
    p.add_argument("--replaces", default="", metavar="D-2", help="earlier decisions this one takes the place of")
    p = sub.add_parser("confirm")
    p.add_argument("--run")
    p.add_argument("ids", nargs="?", default="", metavar="D-1,D-3|all")
    p = sub.add_parser("allow")
    p.add_argument("--run")
    p.add_argument("--text")
    p.add_argument("--limit", default="")
    p = sub.add_parser("add")
    p.add_argument("--run")
    p.add_argument("kind", choices=("epic", "story"))
    p.add_argument("--title")
    p.add_argument("--epic")
    p.add_argument("--depends")
    p = sub.add_parser("mark")
    p.add_argument("--run")
    p.add_argument("id")
    p.add_argument("status")
    p.add_argument("--note")
    for name in ("next", "show"):
        p = sub.add_parser(name)
        p.add_argument("--run")
    sub.add_parser("runs")
    p = sub.add_parser("route")
    p.add_argument("--stop", action="append")
    p.add_argument("--language", default="")
    sub.add_parser("land")
    for name in TEXTS:
        sub.choices[name].add_argument("--stdin", action="store_true", help="read the texts as key: value lines")
        sub.choices[name].add_argument("--text-file", type=Path, help="the same lines, from a file")
    a = ap.parse_args()
    if getattr(a, "text_file", None):
        if not a.text_file.is_file():
            raise SystemExit("there is no file %s" % a.text_file)
        read_texts(a, a.text_file.read_bytes())
    elif getattr(a, "stdin", False):
        read_texts(a, sys.stdin.buffer.read())
    missing = [key for key, needed in TEXTS.get(a.cmd, {}).items() if needed and not getattr(a, key)]
    if missing:
        raise SystemExit("%s needs %s (with --stdin: a line `%s: ...`)" % (a.cmd, missing[0], missing[0]))
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
