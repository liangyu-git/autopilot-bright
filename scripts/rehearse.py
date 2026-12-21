"""Unattended rehearsal: run every command form autopilot will use through this repository's
Claude Code PreToolUse hooks, and report which ones would stop for a person.

    python3 rehearse.py [--repo DIR] [--json]

Nothing runs but the hooks themselves: each gets the hook input a real Bash call would give it.
A form that asks or is denied is shown with the hook's reason and the form to use instead.
Exit code 0 when every form passes, 1 when any would stop a run.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import emit, load_profile, repo_root  # noqa: E402

SHA = "0" * 40


def forms(profile, root):
    """(purpose, command) pairs, written the way the skills tell Claude to write them."""
    base = profile.get("base_branch", "main")
    branch = branch_example(profile)
    wt = str(Path(profile.get("worktree_dir") or (str(root) + "-autopilot")).expanduser() / "example")
    plugin = str(Path(__file__).resolve().parent)
    out = [
        ("start a task", "python3 %s/task.py start example" % plugin),
        ("commit", "cd %s && git add -A && git commit -q -F - <<'EOF'\n%s\nEOF" % (wt, commit_example(profile))),
        ("push the task branch", "cd %s && git push -q -u origin HEAD:%s" % (wt, branch)),
        ("push after a rebase", "cd %s && git push -q --force-with-lease origin HEAD:%s" % (wt, branch)),
        ("fetch the base", "cd %s && git fetch -q origin %s" % (wt, base)),
        ("rebase onto the base", "cd %s && git rebase -q origin/%s" % (wt, base)),
        ("open a draft pull request",
         "cd %s && gh pr create --draft --base %s --head %s --title \"Example\" --body-file /tmp/autopilot-pr.md"
         % (wt, base, branch)),
        ("read a pull request", "gh pr view 1 --json number,headRefOid,state,statusCheckRollup"),
        ("read review comments", "gh api repos/OWNER/REPO/pulls/1/comments --paginate"),
        ("read checks", "gh pr checks 1"),
        ("mark ready", "gh pr ready 1"),
        ("comment on a pull request", "gh pr comment 1 --body-file /tmp/autopilot-comment.md"),
        ("record a decision", "python3 %s/tickets.py decide --run example --by pm --text \"x\"" % plugin),
        ("finish the task", "python3 %s/task.py finish example" % plugin),
    ]
    for group in profile.get("verify") or []:
        cmd = group.get("run", "")
        if cmd:
            cwd = group.get("cwd") or "."
            out.append(("verify: " + group.get("name", cmd), "cd %s && %s" % (os.path.join(wt, cwd), cmd)))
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


def bash_hooks(root):
    """PreToolUse hook commands that apply to Bash, from every settings file Claude reads."""
    files = [root / ".claude/settings.json", root / ".claude/settings.local.json",
             Path.home() / ".claude/settings.json"]
    hooks = []
    for f in files:
        if not f.is_file():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for entry in (data.get("hooks") or {}).get("PreToolUse") or []:
            matcher = entry.get("matcher") or ""
            if matcher and matcher != "*" and "Bash" not in matcher.split("|"):
                continue
            for h in entry.get("hooks") or []:
                if h.get("type", "command") == "command" and h.get("command"):
                    hooks.append({"file": str(f), "command": h["command"],
                                  "timeout": h.get("timeout", 60)})
    return hooks


def decide(stdout, code):
    """allow, ask or deny, and the reason, from what a hook printed and its exit code."""
    if code == 2:
        return "deny", "exit code 2"
    text = stdout.strip()
    if text.startswith("{"):
        try:
            data = json.loads(text)
        except ValueError:
            return "allow", ""
        specific = data.get("hookSpecificOutput") or {}
        decision = specific.get("permissionDecision") or {
            "block": "deny", "approve": "allow"}.get(data.get("decision"), "")
        reason = specific.get("permissionDecisionReason") or data.get("reason") or ""
        if decision in ("ask", "deny"):
            return decision, reason
    return "allow", ""


def run_hook(hook, command, root):
    payload = json.dumps({
        "session_id": "autopilot-rehearsal", "hook_event_name": "PreToolUse",
        "tool_name": "Bash", "tool_input": {"command": command, "description": "rehearsal"},
        "cwd": str(root), "transcript_path": "", "permission_mode": "default",
    })
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(root))
    try:
        p = subprocess.run(["bash", "-c", hook["command"]], input=payload, cwd=root, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=hook["timeout"])
    except subprocess.TimeoutExpired:
        return "ask", "the hook timed out"
    return decide(p.stdout, p.returncode)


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
