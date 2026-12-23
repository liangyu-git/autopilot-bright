"""Where autopilot stands in this repository: profile, team, task worktrees, runs, open PRs.

    sh run status.py [--json]
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TEAM, branch_prefixes, common_dir, current_branch, emit, git, load_profile, main_root, member, read_json, run_of_branch  # noqa: E402
from tickets import front, to_confirm  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def plugin_version():
    try:
        with open(PLUGIN_ROOT / ".claude-plugin/plugin.json", encoding="utf-8") as f:
            return json.load(f).get("version")
    except (OSError, ValueError):
        return None


def worktrees(profile, root):
    base = Path(profile.get("worktree_dir") or "~/%s-autopilot" % root.name).expanduser()
    out = []
    for block in git("worktree", "list", "--porcelain", cwd=root).split("\n\n"):
        fields = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
        wt = Path(fields.get("worktree", ""))
        if base.resolve() not in wt.parents or not wt.is_dir():
            continue
        branch = current_branch(wt)
        runs = []
        run = run_of_branch(wt / profile.get("output_dir", ".autopilot") / "runs", branch)
        if run:
            s = read_json(run / "run.json") or {}
            runs.append(dict({k: s.get(k) for k in ("slug", "mode", "stage", "pr", "updated_at")}, to_confirm=to_confirm(run)))
        out.append({"slug": wt.name, "branch": branch,
                    "dirty": bool(git("status", "--porcelain", cwd=wt, check=False)), "runs": runs})
    return out


def stopped(profile, root, there):
    """Runs whose folder is gone and that never got to their end: the user stopped them, or a bug was not reproduced."""
    out = []
    for f in sorted((common_dir(root) / "autopilot" / "runs").glob("*/run.json")):
        s = read_json(f) or {}
        if s.get("stage") != "stopped" or s.get("slug") in there:
            continue
        done = [read_status(story) for story in sorted(f.parent.glob("stories/*.md"))]
        out.append({"slug": s.get("slug"), "mode": s.get("mode"), "request": s.get("request"), "pr": s.get("pr"), "branch": s.get("branch"),
                    "next": s.get("next"), "note": (s.get("history") or [{}])[-1].get("note"), "records": str(f.parent),
                    "stories": "%d of %d done" % (done.count("done"), len(done)) if done else None, "to_confirm": to_confirm(f.parent)})
    return out


def read_status(story):
    return front(story)[0].get("status")


def open_prs(root):
    if not shutil.which("gh"):
        return None
    try:
        p = subprocess.run(["gh", "pr", "list", "--author", "@me", "--json",
                            "number,title,headRefName,isDraft,url"], cwd=root,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True, timeout=20)
    except subprocess.TimeoutExpired:
        return None
    if p.returncode:
        return None
    return json.loads(p.stdout or "[]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = main_root()
    profile = load_profile(root, required=False)
    report = {"plugin_version": plugin_version(), "repo": str(root), "profile": None}
    if profile:
        report["profile"] = {
            "scopes": profile.get("_scopes"), "base": profile.get("base_branch"),
            "branch": profile.get("branch_template"), "commit": (profile.get("commit") or {}).get("style"),
            "merge": profile.get("merge"), "verify": [v.get("name") for v in profile.get("verify") or []],
            "wait_for_ci": (profile.get("ci") or {}).get("wait_for_checks"),
        }
        report["team"] = {role: member(profile, role) for role in TEAM}
        report["tasks"] = worktrees(profile, root)
        report["stopped"] = stopped(profile, root, [t["slug"] for t in report["tasks"]])
        prs = open_prs(root)
        if prs is not None:
            report["open_prs"] = [p for p in prs if p["headRefName"].startswith(tuple(branch_prefixes(profile)))]
    if args.json:
        emit(report)
        return
    print("autopilot %s in %s" % (report["plugin_version"] or "?", root))
    if not profile:
        print("not set up here yet: run /autopilot:init")
        return
    p = report["profile"]
    print("profile (%s): base %s, branches %s, commits %s, merge %s (%s)" % (
        "+".join(p["scopes"]), p["base"], p["branch"], p["commit"],
        (p["merge"] or {}).get("method"), (p["merge"] or {}).get("policy")))
    print("verify: %s; wait for CI: %s" % (", ".join(p["verify"]) or "none", p["wait_for_ci"]))
    print("team: " + ", ".join(report["team"].values()))
    print("tasks: %d" % len(report["tasks"]))
    for t in report["tasks"]:
        for r in t["runs"] or [{"slug": t["slug"], "mode": "?", "stage": "?", "pr": None}]:
            print("  %-28s %-6s %-10s PR %s%s" % (t["slug"], r.get("mode"), r.get("stage"),
                                                  r.get("pr") or "-", "  (uncommitted changes)" if t["dirty"] else ""))
            if r.get("to_confirm"):
                print("    decisions the user may want to look at: %s (tickets.py confirm --run %s tells them)" % (", ".join(r["to_confirm"]), r["slug"]))
    for r in report["stopped"]:
        print("stopped, not finished: %s (%s%s)%s\n  request: %s\n  next would be: %s\n  records: %s\n  goes on when the user says so or "
              "gives the request again: task.py start %s" % (
                  r["slug"], r["mode"], ", " + r["stories"] if r["stories"] else "", ": " + r["note"] if r["note"] else "",
                  " ".join((r["request"] or "").split())[:200], r["next"] or "-", r["records"], r["slug"]))
        if r["to_confirm"]:
            print("  decisions the user may want to look at: %s (tickets.py confirm --run %s tells them)" % (", ".join(r["to_confirm"]), r["slug"]))
    if "open_prs" in report:
        print("open autopilot PRs: %d" % len(report["open_prs"]))
        for pr in report["open_prs"]:
            print("  #%s %s%s" % (pr["number"], pr["title"], " (draft)" if pr["isDraft"] else ""))


if __name__ == "__main__":
    main()
