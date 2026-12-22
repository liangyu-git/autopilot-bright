"""Unattended rehearsal: run every command form autopilot will use through this repository's
Claude Code PreToolUse hooks, and report which ones would stop for a person.

    sh run rehearse.py [--repo DIR] [--json]

Nothing runs but the hooks themselves: each gets the hook input a real Bash call would give it.
A form that asks or is denied is shown with the hook's reason and the form to use instead.
Exit code 0 when every form passes, 1 when any would stop a run.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import emit, load_profile, repo_root  # noqa: E402

SHA = "0" * 40
PATIENCE = 30  # seconds for one answer; a hook may take longer than anyone wants to wait here


def forms(profile, root):
    """(purpose, command) pairs, written the way the skills tell Claude to write them."""
    base = profile.get("base_branch", "main")
    branch = branch_example(profile)
    plugin = str(Path(__file__).resolve().parent)
    out = [
        ("start a task", "sh %s/run task.py start example" % plugin),
        ("commit", "git commit -q -F - <<'EOF'\n%s\nEOF" % commit_example(profile)),
        ("push the task branch", "git push -q -u origin HEAD:%s" % branch),
        ("push after a rebase", "git push -q --force-with-lease origin HEAD:%s" % branch),
        ("fetch the base", "git fetch -q origin %s" % base),
        ("rebase onto the base", "git rebase -q origin/%s" % base),
        ("open a draft pull request",
         "gh pr create --draft --base %s --head %s --title 'Example' --body-file /tmp/autopilot-pr.md"
         % (base, branch)),
        ("read a pull request", "gh pr view 1 --json number,headRefOid,state,statusCheckRollup"),
        ("read review comments", "gh api repos/OWNER/REPO/pulls/1/comments --paginate"),
        ("wait for the checks", "sh %s/run checks.py 1" % plugin),
        ("mark ready", "gh pr ready 1"),
        ("comment on a pull request", "gh pr comment 1 --body-file /tmp/autopilot-comment.md"),
        ("record a decision", "sh %s/run tickets.py decide --run example --by pm --stdin <<'END_OF_TEXT'\ntext: Example\nEND_OF_TEXT"
         % plugin),
        ("finish the task", "sh %s/run task.py finish example" % plugin),
    ]
    for group in profile.get("verify") or []:
        cmd = group.get("run", "")
        if cmd:
            out.append(("verify: " + group.get("name", cmd), cmd))
    return out


def branch_example(profile):
    template = profile.get("branch_template") or "dev/{user}/autopilot-{slug}"
    return (template.replace("{user}", profile.get("user") or "me").replace("{slug}", "example")
            .replace("{type}", "feat").replace("{id}", "1"))


def commit_example(profile):
    style = (profile.get("commit") or {}).get("style", "conventional")
    if style == "bracket-sections":
        sections = (profile.get("commit") or {}).get("sections") or ["what", "why", "how"]
        return "\n\n".join("[%s] Example %s" % (s, s) for s in sections)
    if style == "conventional":
        return "feat: add example\n\nWhy it changes."
    return "Add example\n\nWhy it changes."


def matches_bash(matcher):
    """Whether a hook's matcher covers the Bash tool, as Claude Code reads it: names in a list, and
    anything with another character is an unanchored regular expression."""
    if matcher in ("", "*"):
        return True
    if re.fullmatch(r"[\w\s,|-]+", matcher, re.A):
        return "Bash" in [name.strip() for name in re.split(r"[|,]", matcher)]
    try:
        return bool(re.search(matcher, "Bash"))
    except re.error:  # JavaScript allows it, Python does not: better one hook too many
        return True


QUOTED = r"'[^']*'|\"(?:\\.|[^\"\\])*\"|\\."
# What may stand before a command without being it: an assignment, a program that only starts another.
BEFORE = re.compile(r"(?:\w+=(?:%s|[^\s'\"\\])*|(?:timeout|time|nice|nohup|stdbuf|command|builtin)"
                    r"(?:\s+(?:-[a-zA-Z]\s+\w+(?=\s+[-\d])|-\S+|\d[\w.]*))*)\s+" % QUOTED, re.S)
# A shell's own words, and programs that start one named in their arguments.
COMPOUND = re.compile(r"(?:if|for|while|until|case|select|function|env|xargs|eval|exec|sudo|(?:ba|da|z)?sh\s+-\w*c)\b|\[\[|\{|\w+\s*\(")


def parts_of(command):
    """The single commands in a Bash input, each also without what stands before it; None when the
    input cannot be taken apart here."""
    heredoc = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*)\n(.*?)^\s*\3$", re.S | re.M)
    if any(not m.group(2) and re.search(r"\$\(|`", m.group(4)) for m in heredoc.finditer(command)):
        return None
    command = re.sub(r"\s*\d?>&\d", "", heredoc.sub(r"\1", command))
    pieces = r"(?:%s|[^;&|\n'\"\\])+" % QUOTED
    if re.search(r"['\"]", re.sub(pieces, "", command)) or re.search(r"[<>]\(", re.sub(QUOTED, "", command)):
        return None
    out = []
    for part in re.findall(pieces, command):
        part = part.strip()
        if part.startswith("("):
            part = part[1:].strip()
        if part.endswith(")") and "(" not in part:
            part = part[:-1].strip()
        out.append(part)
        while BEFORE.match(part):
            part = part[BEFORE.match(part).end():]
            out.append(part)
        if COMPOUND.match(part):
            return None
    return out


def applies(hook, command):
    """Whether the hook's `if`, one permission rule, lets it run for this command."""
    rule = re.fullmatch(r"\s*(\w+)\s*(?:\((.*)\))?\s*", hook.get("if") or "Bash", re.S)
    if not rule:
        return True
    tool, pattern = rule.groups()
    if tool != "Bash":
        return False
    if pattern in (None, "", "*"):
        return True
    pattern = re.sub(r":\*$", " *", pattern)
    parts = parts_of(command)
    if parts is None:
        return True  # so does Claude Code when it cannot split the input
    if re.search(r"\$\(|`|\$\w|\$\{", re.sub(r"'[^']*'", "", " ; ".join(parts))):
        if " " in re.sub(r" \*$", "", pattern):
            return True  # Claude Code runs it: it cannot know what the shell fills in
        for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", command):
            parts += parts_of(inner[0] or inner[1]) or [""]
    regex = ".*".join(re.escape(piece) for piece in pattern.split("*"))
    if pattern.endswith(" *") and pattern.count("*") == 1:
        regex = re.escape(pattern[:-2]) + r"(\s.*)?"
    return any(re.fullmatch(regex, part, re.S) for part in parts)


def bash_hooks(root):
    """The PreToolUse hooks for Bash that can stop a command, from every settings file Claude reads."""
    # The last file wins where they disagree.
    files = [Path.home() / ".claude/settings.json", root / ".claude/settings.json",
             root / ".claude/settings.local.json"]
    hooks, is_off = [], False
    for f in files:
        if not f.is_file():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        is_off = data.get("disableAllHooks", is_off)
        for entry in (data.get("hooks") or {}).get("PreToolUse") or []:
            if not matches_bash(entry.get("matcher") or ""):
                continue
            for h in entry.get("hooks") or []:
                if h.get("async") or h.get("asyncRewake"):  # runs beside the command
                    continue
                if h.get("type", "command") == "command" and h.get("command"):
                    hooks.append({"file": str(f), "command": h["command"], "args": h.get("args"),
                                  "if": h.get("if"), "timeout": h.get("timeout", 600),
                                  "onFailure": h.get("onFailure")})
    return [] if is_off else hooks


def decide(stdout, code, blocks_on_failure=False):
    """allow, ask or deny, and the reason, from what a hook printed and its exit code."""
    failed = ("deny", "the hook failed, and its onFailure is block") if blocks_on_failure else ("allow", "")
    if code == 2:
        return "deny", "exit code 2"
    if code and blocks_on_failure:
        return failed
    text = stdout.strip()
    if text.startswith("{"):
        try:
            data = json.loads(text)
        except ValueError:
            return failed
        specific = data.get("hookSpecificOutput") or {}
        decision = specific.get("permissionDecision") or {
            "block": "deny", "approve": "allow"}.get(data.get("decision"), "")
        reason = specific.get("permissionDecisionReason") or data.get("reason") or ""
        if decision in ("ask", "deny"):
            return decision, reason
    return "allow", ""


def run_hook(hook, command, root):
    if "timed_out" in hook:
        return hook["timed_out"]  # it would only take as long again
    blocks = hook["onFailure"] == "block"
    payload = json.dumps({
        "session_id": "autopilot-rehearsal", "hook_event_name": "PreToolUse",
        "tool_name": "Bash", "tool_input": {"command": command, "description": "rehearsal"},
        "cwd": str(root), "transcript_path": "", "permission_mode": "default",
    })
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(root))
    call = ["bash", "-c", hook["command"]]
    if hook["args"] is not None:  # started without a shell, so Claude Code fills in the folder itself
        call = [word.replace("${CLAUDE_PROJECT_DIR}", str(root)) for word in [hook["command"], *hook["args"]]]
    try:
        p = subprocess.run(call, input=payload, cwd=root, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=min(hook["timeout"], PATIENCE))
    except subprocess.TimeoutExpired:
        if hook["timeout"] > PATIENCE:
            hook["timed_out"] = "ask", "no answer within %s seconds" % PATIENCE
        else:
            hook["timed_out"] = ("deny", "the hook timed out, and its onFailure is block") if blocks else ("allow", "")
        return hook["timed_out"]
    except OSError:
        return decide("", 127, blocks)
    return decide(p.stdout, p.returncode, blocks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = repo_root(args.repo)
    profile = load_profile(root, required=False) or {}
    hooks = bash_hooks(root)
    results = []
    for purpose, command in forms(profile, root):
        stops = []
        for hook in hooks:
            if not applies(hook, command):
                continue
            decision, reason = run_hook(hook, command, root)
            if decision != "allow":
                stops.append({"hook": hook["command"], "decision": decision, "reason": reason[:400]})
        results.append({"purpose": purpose, "command": command, "stops": stops})
    stopping = [r for r in results if r["stops"]]
    if args.json:
        emit({"hooks": len(hooks), "forms": len(results), "stopping": stopping})
    else:
        print("%d hook(s), %d command forms rehearsed" % (len(hooks), len(results)))
        for r in results:
            mark = "STOP" if r["stops"] else " ok "
            print("[%s] %s" % (mark, r["purpose"]))
            for s in r["stops"]:
                print("       %s by %s: %s" % (s["decision"], s["hook"].split("/")[-1].strip("\""), s["reason"][:200]))
        print("unattended: %s" % ("no" if stopping else "yes"))
    sys.exit(1 if stopping else 0)


if __name__ == "__main__":
    main()
