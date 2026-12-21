"""Where autopilot stands in this repository: profile, team, task worktrees, runs, open PRs.

    python3 status.py [--json]
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import TEAM, emit, git, load_profile, main_root, member  # noqa: E402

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
        if base not in wt.parents:
            continue
        runs = []
        for f in sorted((wt / profile.get("output_dir", ".autopilot") / "runs").glob("*/run.json")):
            try:
                s = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            runs.append({k: s.get(k) for k in ("slug", "mode", "stage", "pr", "updated_at")})
        out.append({"slug": wt.name, "branch": fields.get("branch", "").replace("refs/heads/", ""),
                    "dirty": bool(git("status", "--porcelain", cwd=wt, check=False)), "runs": runs})
    return out


def open_prs(root):
    if not shutil.which("gh"):
        return None
    p = subprocess.run(["gh", "pr", "list", "--author", "@me", "--json",
                        "number,title,headRefName,isDraft,url"], cwd=root,
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       universal_newlines=True, timeout=20)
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
        prs = open_prs(root)
        if prs is not None:
            prefix = (profile.get("branch_template") or "").split("{slug}")[0].replace("{user}", profile.get("user") or "")
            fix_prefix = (profile.get("fix_branch_template") or "").split("{id}")[0].replace("{user}", profile.get("user") or "")
            report["open_prs"] = [p for p in prs if prefix and p["headRefName"].startswith(prefix)
                                  or fix_prefix and p["headRefName"].startswith(fix_prefix)]
    if args.json:
        emit(report)
        return
    print("autopilot-bright %s in %s" % (report["plugin_version"] or "?", root))
    if not profile:
        print("not set up here yet: run /autopilot-bright:init")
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
    if "open_prs" in report:
        print("open autopilot PRs: %d" % len(report["open_prs"]))
        for pr in report["open_prs"]:
            print("  #%s %s%s" % (pr["number"], pr["title"], " (draft)" if pr["isDraft"] else ""))


if __name__ == "__main__":
    main()
