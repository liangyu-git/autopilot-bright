"""The plugin's Claude Code hooks. They read the hook input on stdin.

    sh run hooks.py stop           Stop: keep the session that conducts a run going until it
                                    is done or stopped (the way /goal does, without a model call); then ring once
    sh run hooks.py where          SessionStart (compact, resume, fork): tell the session where its run was
    sh run hooks.py open           SessionStart (startup, clear): tell the user that a run here is not finished
    sh run hooks.py pre-compact    PreCompact: say what the summary must keep
    sh run hooks.py cut            Interrupt: the strip says that the run is paused, also after a restart
    sh run hooks.py clicked        PermissionRequest: note what a person is asked about while a run is open
    sh run hooks.py call           Notification (permission_prompt): the prompt has waited; ring, and say so in
                                    the window's title
    sh run hooks.py hold           PreToolUse (SendMessage): no message to a subagent while several runs are open
    sh run hooks.py told           PostToolUse (task.py start): show the user what start found;
                                    Claude, when only asked to, kept it for the final report

hooks/hooks.json starts them through `sh hook <name>`, which leaves out Python where a hook has
nothing to do, so the plugin costs next to nothing in sessions that do not use it. A new reason for
a hook to act belongs in that file too. A hook that fails lets Claude go on: it never blocks on its
own error.
"""

import datetime
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import common_dir, load_profile, read_json, slug, write_json  # noqa: E402
from messages import Text, say  # noqa: E402
from rehearse import split  # noqa: E402

QUEUED_FOR = 60  # seconds: what is queued is read when the turn ends; older than this it was lost, and wakes nobody
STOP_CAP = 40  # blocks per step before the gate lets go; a new stage or next step resets it
WORKERS = ("subagent", "teammate", "workflow")  # they report back, and Claude is woken


def git_common_dir(cwd):
    try:
        return common_dir(cwd or None)
    except (OSError, SystemExit):  # no repository, or no such folder
        return None


def markers(cwd):
    common = git_common_dir(cwd)
    if not common:
        return []
    out = []
    for f in sorted((common / "autopilot" / "active").glob("*.json")):
        data = read_json(f)
        if data:
            out.append((f, data))
    return out


def started_here(marker, data, transcript):
    """Whether this session started the run: bound before, or its transcript holds the command
    that created it. Several sessions may run in one repository at once."""
    if data.get("session") == SESSION:
        return True
    if data.get("session") or not transcript:
        return False
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for line in f:
                named = re.search(r"tickets\.py new .*?--slug (\S+)", line)
                if named and slug(named.group(1)) == data.get("slug"):
                    data["session"] = SESSION
                    write_json(marker, data)
                    return True
    except OSError:
        return False
    return False


def waits_for(task, profile):
    """Whether the run goes on when this background task ends: somebody at work, CI, a check. A server or a
    watcher never ends, and a session that rests beside one rests for good."""
    if task.get("type") in WORKERS:
        return True
    command = task.get("command") or ""
    if task.get("type") not in ("shell", "monitor") or not command:
        return False
    checks = [v.get("run") for v in profile.get("verify") or []] + [(profile.get("ci") or {}).get("command")]
    parts = whole(command)
    if any(re.fullmatch(r"sh .*/run['\"]? checks\.py\b.*", part) for part in parts):
        return True
    # Each command as a whole: `make` is not `make serve`, and a test that watches never ends.
    return any(run and any(parts[n:n + len(whole(run))] == whole(run) for n in range(len(parts))) for run in checks)


def whole(command):
    """The single commands of a Bash input, without what stands before them and where their output goes."""
    return [ways[-1] for ways in split(command) or [[command.strip()]]]


def tail(transcript):
    """The end of a transcript, which may be long; empty when there is none."""
    try:
        with open(transcript or "", "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 400_000))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def is_queued(transcript):
    """Whether a subagent has just ended whose report starts the next turn: it is in `background_tasks` no more, and Claude
    reads it only when this turn is over. The transcript tells, and its form is nobody's promise. So two things in it
    must agree, and in doubt the answer is no: a session that is held for nothing goes on, one that rests for nothing
    rests for good."""
    ended, taken, seen, is_report = {}, 0, "", False
    for line in tail(transcript).splitlines():
        try:
            entry = json.loads(line) if '"queue-operation"' in line else None
        except ValueError:  # the first line may be cut
            continue
        if not isinstance(entry, dict) or entry.get("type") != "queue-operation":
            seen += line if ended else ""
            continue
        if entry.get("operation") != "enqueue":
            taken += bool(ended)
            continue
        # A subagent's report is noted without its text, and right after it the notice that names it. That notice
        # alone wakes nobody, and the one about a command does not always.
        notice = re.match(r"<task-notification>\s*<task-id>([\w-]+)</task-id>", str(entry.get("content") or ""))
        if notice and is_report and '<summary>Agent "' in entry["content"] and is_fresh(entry.get("timestamp")):
            ended[notice.group(1)] = len(seen)
        is_report = "content" not in entry
    # Not taken out of the queue, and nothing in the conversation speaks of it since.
    return len(ended) > taken and any(name not in seen[start:] for name, start in ended.items())


def is_fresh(timestamp):
    try:
        came = datetime.datetime.strptime(str(timestamp)[:19] + "+0000", "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except ValueError:
        return False
    return time.time() - came < QUEUED_FOR


def awaited(event):
    """Whether something wakes the session: it runs in the background and will end, or it has ended and is queued."""
    tasks = event.get("background_tasks") or []
    if any(task.get("type") in WORKERS for task in tasks) or is_queued(event.get("transcript_path")):
        return True
    profile = load_profile(event.get("cwd"), required=False) or {} if tasks else {}
    return any(waits_for(task, profile) for task in tasks)


def clear_up(event):
    """The empty folder of a finished task, which its shell stood in until now."""
    common = git_common_dir(event.get("cwd"))
    if common and (common / "autopilot" / "leftover").exists():
        from common import main_root
        from task import sweep
        sweep(load_profile(event.get("cwd")), main_root(event.get("cwd")))


def stop(event):
    try:
        clear_up(event)
    except (Exception, SystemExit):  # nothing waits for it
        pass
    profile = None
    for marker, data in markers(event.get("cwd")):
        if not started_here(marker, data, event.get("transcript_path")):
            continue
        if profile is None:
            profile = load_profile(event.get("cwd"), required=False) or {}
            tasks = event.get("background_tasks") or []
            if awaited(event):
                return
        goal = profile.get("goal") or {}
        if goal.get("enabled") is False:
            return
        cap = int(goal.get("max_continues") or STOP_CAP)
        if data.get("blocks", 0) >= cap:
            continue  # stuck: let go of this one, not of the session's other runs
        data["blocks"] = data.get("blocks", 0) + 1
        write_json(marker, data)
        if not Path(data.get("worktree") or "").is_dir():
            print(json.dumps({"decision": "block", "reason": (
                "The task worktree {worktree} of autopilot run `{slug}` is gone. When the run should go on: "
                "`sh <plugin>/scripts/run task.py start {slug}` makes it again, as far as it was pushed or committed. "
                "When it should not: `sh <plugin>/scripts/run task.py finish {slug}` ends it.").format(
                    slug=data.get("slug"), worktree=data.get("worktree"))}))
            return
        reason = (
            "autopilot run `{slug}` ({mode}) is not finished: it is at stage `{stage}`. "
            "Next: {next} Run folder: {run}. Keep going without asking the user. "
            "Only when the user has just asked to stop the run: record it with "
            "`sh <plugin>/scripts/run tickets.py stage stopped --asked`, and say that giving the request again picks it up. "
            "If a hard stop in the rules applies, record it first with "
            "`sh <plugin>/scripts/run tickets.py stage stopped --stdin` and a line `note: <why>` (a quoted heredoc) "
            "(in the task worktree {worktree}), then report."
        ).format(**{k: data.get(k, "") for k in ("slug", "mode", "stage", "next", "run", "worktree")})
        reason += allowed(data)
        if tasks:
            reason += (" Still running in the background: %s. That is nothing the run can wait for: stop what you started "
                       "yourself and need no longer (a dev server after its screenshots)." % "; ".join(
                           str(t.get("command") or t.get("description") or t.get("type"))[:200] for t in tasks))
        print(json.dumps({"decision": "block", "reason": reason}))
        return
    ended()


def ended():
    """The report is there and the user may be in another room or window."""
    import flight
    view = flight.ring(SESSION)
    if view:
        what = "PR #%s" % view["pr"] if view.get("pr") else ", ".join(view["runs"])
        text = Text("autopilot has arrived: %s", what) if view["phase"] == "landed" else Text("autopilot needs you: %s", what)
        shout("\U0001F6EC " + say(text, view["language"]))


def shout(title):
    """A bell, and a title that is seen from another window."""
    print(json.dumps({"terminalSequence": "\x1b]0;%s\x07\x07" % re.sub(r"[\x00-\x1f\x7f]", " ", title)}))


def allowed(data):
    """What the user said yes to in this run: the conversation may have lost it."""
    return " The user has allowed in this run: %s." % "; ".join(data["allowed"]) if data.get("allowed") else ""


def where(event):
    lines = []
    for marker, data in markers(event.get("cwd")):
        if data.get("session") != SESSION:
            if event.get("source") == "fork" and mentions(event.get("transcript_path"), data.get("worktree")):
                lines.append(
                    "This conversation was forked from one that conducts autopilot run `{slug}`, and that one may still be "
                    "working on it. Leave the run, its task worktree {worktree} and its records alone, unless the user asks "
                    "for the run to go on here: then `sh <plugin>/scripts/run task.py start {slug}` takes it over."
                    .format(slug=data.get("slug"), worktree=data.get("worktree")))
            continue
        lines.append(
            "You are conducting autopilot run `{slug}` ({mode}), stage `{stage}`. Next: {next} "
            "Its state is on disk: run folder {run}, task worktree {worktree}. Re-read the "
            "skill's rules file and `sh <plugin>/scripts/run tickets.py show` in the worktree "
            "before the next step; do not redo finished stages.".format(
                **{k: data.get(k, "") for k in ("slug", "mode", "stage", "next", "run", "worktree")}) + allowed(data))
    if lines:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": "\n".join(lines)[:9000]}}))


def unfinished(event):
    """A new session draws no strip for a run of another one, and the user would think that the work is gone."""
    told, known, language = [], [], None
    for _, data in markers(event.get("cwd")):
        state = read_json(Path(data.get("run") or "") / "run.json") or {}
        language = language or state.get("language")
        wish = " ".join(str(state.get("request") or "").split())
        told.append("- %s" % (wish[:79] + "\u2026" if len(wish) > 80 else wish or data.get("slug")))
        known.append("`%s` (stage `%s`, task worktree %s)" % (data.get("slug"), data.get("stage"), data.get("worktree")))
    common = git_common_dir(event.get("cwd"))
    for f in sorted((common / "autopilot" / "runs").glob("*/run.json")) if common else []:
        state = read_json(f) or {}
        if state.get("stage") == "stopped":
            known.append("`%s` (stopped before its end, not finished whatever its branch looks like; its records are in %s)" % (
                state.get("slug"), f.parent))
    if known and not told:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": left(known)}}))
    if told:
        lead = say("autopilot has work here that is not finished. Type \u201ccontinue\u201d to go on with it, unless another window is "
                   "at it, or \u201cstop the run\u201d to end it:", language)
        print(json.dumps({"systemMessage": "\n".join([lead] + told), "hookSpecificOutput": {
            "hookEventName": "SessionStart", "additionalContext": left(known)}}, ensure_ascii=False))


def left(known):
    return ("Autopilot runs in this repository that are not finished, from other sessions: %s. Leave them alone until the user speaks of "
            "them (\"where was I\", \"continue\"). When they say to go on: read <plugin>/references/rules.md, then "
            "`sh <plugin>/scripts/run task.py start <slug>` takes the run over, and it goes on to its end as its skill says. <plugin> is %s."
            % (", ".join(known), Path(__file__).resolve().parent.parent))[:9000]


def mentions(transcript, text):
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            return bool(text) and any(json.dumps(text)[1:-1] in line or text in line for line in f)
    except (OSError, TypeError):
        return False


def pre_compact(event):
    if any(data.get("session") == SESSION for _, data in markers(event.get("cwd"))):
        print("This session conducts an autopilot run whose state is saved on disk. Keep in the "
              "summary: the run slug, mode, stage, the next step, the task worktree and run folder "
              "paths, the pull request number, open review findings, and decisions not yet logged. "
              "Drop file contents, diffs, test output and logs: they are in the worktree.")


def told(event):
    response = event.get("tool_response")
    text = response.get("stdout", "") if isinstance(response, dict) else str(response or "")
    started = json.loads(text[text.index("{"):text.rindex("}") + 1])
    if started.get("tell_the_user"):
        lead = say("autopilot carries on, but look at this:", started.get("language"))
        print(json.dumps({"systemMessage": "\n- ".join([lead] + started["tell_the_user"])}, ensure_ascii=False))


def conducted(event):
    """The open run this session works on: its marker's file and data, or None."""
    return next(((f, data) for f, data in markers(event.get("cwd")) if data.get("session") == SESSION), None)


def hold(event):
    """Claude Code wakes a subagent in the folder where the conversation stands, and with several bugs side by side that is
    another bug's. What it would commit there is on the wrong branch."""
    if event.get("agent_id") or sum(data.get("session") == SESSION for _, data in markers(event.get("cwd"))) < 2:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": (
        "Several autopilot runs are open, and a message would wake this subagent in another run's folder. Wait for its report. "
        "Then cd into its worktree and do the rest yourself, or start a new subagent from there.")}}))


def early(event, is_any=False):
    """Where a click is noted between the user's /autopilot command and the run it makes: nothing is open yet, and they
    may have left already. None when the last thing they asked for was no run; `is_any`: nor other work of autopilot,
    such as a merge."""
    common = git_common_dir(event.get("cwd"))
    if not common or not (common / "autopilot").is_dir():
        return None
    _, command, since = tail(event.get("transcript_path")).rpartition("<command-name>/")
    # Once it has its run, that one keeps the notes; and after the run the user is there again.
    has_run = re.search(r'"command": ?"[^"]*tickets\.py (new|stage|show)', since)
    is_run = command and re.match(r"autopilot:(quick|full|fix)</command-name>", since) and not has_run
    is_other = is_any and re.search(r'"skill": ?"autopilot:', since)
    return common / "autopilot" / "early" / (slug(SESSION) + ".json") if is_run or is_other else None


def cut(event):
    import flight
    flight.interrupt(SESSION)


def clicked(event):
    """What stopped a run for a click goes into its report; nobody would know otherwise what cost the time."""
    if event.get("tool_name") == "AskUserQuestion":
        return
    marker, data = conducted(event) or (early(event), {})
    if not marker:
        import flight
        ended = flight.unreported(SESSION)
        profile = load_profile(event.get("cwd"), required=False) if ended else None
        # After the end and before the report: in the run's records, where `finish` and the doctor find it.
        marker = next((f for name in ended["runs"] for f in (
            Path(profile.get("worktree_dir") or "").expanduser() / name / (profile.get("output_dir") or ".autopilot") / "runs" / name / "run.json",
            (git_common_dir(event.get("cwd")) or Path()) / "autopilot" / "runs" / name / "run.json") if f.is_file()), None) if profile else None
    if not marker:
        return
    data = data or read_json(marker) or {}
    given = event.get("tool_input") or {}
    what = " ".join(str(given.get("command") or given.get("file_path") or "").split())[:1000]
    clicks = data.setdefault("clicks", [])
    clicks.append(time.strftime("%H:%M ") + ("%s: %s" % (event.get("tool_name"), what) if what else str(event.get("tool_name"))))
    del clicks[:-50]
    write_json(marker, data)


def call(event):
    import flight
    found = conducted(event)
    data = found[1] if found else {}
    # Between the end of the run and its report there is no open run any more, and the user still waits.
    late = None if found else flight.unreported(SESSION)
    if not found and not late and early(event, is_any=True):
        late = {"language": (load_profile(event.get("cwd"), required=False) or {}).get("language"), "runs": ["/autopilot"]}
    if found or late:
        language = late["language"] if late else (read_json(Path(data.get("run") or "") / "run.json") or {}).get("language")
        shout("\U0001F514 " + say(Text("autopilot needs you: %s", data.get("slug") or ", ".join(late["runs"])), language))


SESSION = ""


def main():
    global SESSION
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    SESSION = event.get("session_id") or ""
    handler = {"stop": stop, "where": where, "open": unfinished, "pre-compact": pre_compact, "told": told,
               "cut": cut, "hold": hold, "clicked": clicked, "call": call}.get(
        sys.argv[1] if len(sys.argv) > 1 else "")
    if handler and SESSION:
        try:
            if handler is stop:
                import flight  # only here: the other hooks stay quick
                flight.rest(SESSION, lambda: awaited(event))
            handler(event)
        except (Exception, SystemExit):  # a broken hook must never trap the session
            pass


if __name__ == "__main__":
    main()
