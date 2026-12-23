"""The plugin's Claude Code hooks. They read the hook input on stdin.

    sh run hooks.py stop           Stop: keep the session that conducts a run going until it
                                    is done or stopped (the way /goal does, without a model call)
    sh run hooks.py where          SessionStart (compact, resume, fork): tell the session where its run was
    sh run hooks.py pre-compact    PreCompact: say what the summary must keep
    sh run hooks.py told           PostToolUse (task.py start): show the user what start found;
                                    Claude, when only asked to, kept it for the final report

Every hook exits 0 at once outside a git repository or when no run is open, so the plugin costs
nothing in sessions that do not use it. A hook that fails lets Claude go on: it never blocks
on its own error.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_profile, read_json, slug, write_json  # noqa: E402
from messages import say  # noqa: E402
from rehearse import split  # noqa: E402

STOP_CAP = 40  # blocks per step before the gate lets go; a new stage or next step resets it
WORKERS = ("subagent", "teammate", "workflow")  # they report back, and Claude is woken


def git_common_dir(cwd):
    try:
        p = subprocess.run(["git", "rev-parse", "--git-common-dir"],
                           cwd=cwd or None, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (Path(cwd or ".") / p.stdout.strip()).resolve() if p.returncode == 0 and p.stdout.strip() else None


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


def awaited(event):
    """Whether something runs in the background that wakes the session when it ends."""
    tasks = event.get("background_tasks") or []
    if any(task.get("type") in WORKERS for task in tasks):
        return True
    profile = load_profile(event.get("cwd"), required=False) or {} if tasks else {}
    return any(waits_for(task, profile) for task in tasks)


def stop(event):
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
            "Only when the user has just asked to stop the run: record it with the command below, "
            "note `the user stopped it`, and say that giving the request again picks it up. "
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


SESSION = ""


def main():
    global SESSION
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    SESSION = event.get("session_id") or ""
    handler = {"stop": stop, "where": where, "pre-compact": pre_compact,
               "told": told}.get(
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
