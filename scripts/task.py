"""A task's own worktree, so the user's checkout is never touched and runs can go in parallel.

    sh run task.py start <slug> [--kind feat|fix] [--id N] [--base B] [--branch NAME]
    sh run task.py finish <slug> [--force] [--delete-branch]
    sh run task.py list
    sh run task.py path <slug>

start makes <worktree_dir>/<slug> on a new branch from origin/<base> (or on the branch when it
already exists, to resume), copies the profile's untracked files (worktree_copy, e.g. .env)
and runs its worktree_setup commands there. It prints JSON with the path and the branch.
finish refuses a worktree with uncommitted or unpushed work unless --force.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import common_dir, emit, git, load_profile, main_root, slug  # noqa: E402
from tickets import take_over  # noqa: E402


def worktree_dir(profile, root):
    return Path(profile.get("worktree_dir") or "~/%s-autopilot" % root.name).expanduser()


def branch_name(profile, slug, kind, ident):
    template = profile.get("fix_branch_template" if kind == "fix" else "branch_template") or (
        "dev/{user}/autopilot-fix-{id}" if kind == "fix" else "dev/{user}/autopilot-{slug}")
    # A tracker's id stays as it is written, but for what git takes in no branch name.
    ident = re.sub(r"([\s~^:?*\[\]\\\x00-\x1f\x7f]|\.\.|@\{|//)+", "-", str(ident or slug)).strip("-./")
    name = (template.replace("{user}", profile.get("user") or "me").replace("{slug}", slug)
            .replace("{id}", ident).replace("{type}", kind))
    if git("check-ref-format", "--branch", name, check=False) != name:
        raise SystemExit("not a valid branch name: " + name)
    return name


def cmd_start(a, profile, root):
    base = a.base or profile.get("base_branch") or "main"
    branch = a.branch or branch_name(profile, a.slug, a.kind, a.id)
    path = worktree_dir(profile, root) / a.slug
    from doctor import preflight
    stop, know = preflight(root, dict(profile, base_branch=base))
    take_over(a.slug)
    if path.exists():
        # The work so far is there: say what is wrong, and let the run go as far as it can.
        emit({"path": str(path), "branch": branch, "base": base, "resumed": True, "tell_the_user": stop + know})
        return
    if stop:
        raise SystemExit("autopilot did not start; nothing was changed.\n- " + "\n- ".join(stop + know)
                         + "\nStop here and tell the user this. Do not start with another base branch or remote "
                           "instead: which one is right is the user's to say.")
    path.parent.mkdir(parents=True, exist_ok=True)
    git("fetch", "-q", "origin", base, cwd=root)
    local = git("rev-parse", "--verify", "-q", "refs/heads/" + branch, cwd=root, check=False)
    remote = git("ls-remote", "--heads", "origin", branch, cwd=root, check=False)
    if local:
        git("worktree", "add", "-q", str(path), branch, cwd=root)
    elif remote:
        git("fetch", "-q", "origin", "%s:%s" % (branch, branch), cwd=root)
        git("worktree", "add", "-q", str(path), branch, cwd=root)
    else:
        git("worktree", "add", "-q", "--no-track", "-b", branch, str(path), "origin/" + base, cwd=root)
    for rel in profile.get("worktree_copy") or []:
        src = root / rel
        if src.is_file() and not (path / rel).exists():
            (path / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, path / rel)
    records, kept = run_folders(profile, root, path, a.slug)
    if kept.is_dir() and not records.exists():
        shutil.copytree(kept, records)  # feedback on an earlier run starts from its documents
    setup = []
    for cmd in profile.get("worktree_setup") or []:
        p = subprocess.run(cmd, shell=True, cwd=path, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        setup.append({"run": cmd, "ok": p.returncode == 0, "tail": p.stdout[-800:]})
    emit({"path": str(path), "branch": branch, "base": base, "resumed": bool(local or remote),
          "setup": setup, "tell_the_user": know})


def run_folders(profile, root, path, slug):
    """Where a run's records are in its worktree, and where they are kept when git does not."""
    out = (profile.get("output_dir") or ".autopilot").strip("/")
    return path / out / "runs" / slug, common_dir(root) / "autopilot" / "runs" / slug


def unpushed(path):
    upstream = git("rev-parse", "--abbrev-ref", "@{u}", cwd=path, check=False)
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=path, check=False)
    # Ask the remote itself: a single-branch clone does not track the task branch, so its
    # remote-tracking refs say nothing about what was pushed.
    push_url = git("remote", "get-url", "--push", "origin", cwd=path, check=False) or "origin"
    remote = git("ls-remote", push_url, "refs/heads/" + branch, cwd=path, check=False).split()
    if remote:
        sha = remote[0]
        if sha == git("rev-parse", "HEAD", cwd=path, check=False):
            return 0
        ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", sha, "HEAD"], cwd=str(path),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if ancestor:
            return int(git("rev-list", "--count", sha + "..HEAD", cwd=path, check=False) or 0)
    target = upstream or ("origin/" + branch)
    if not git("rev-parse", "--verify", "-q", target, cwd=path, check=False):
        return int(git("rev-list", "--count", "HEAD", "--not", "--remotes", cwd=path, check=False) or 0)
    return int(git("rev-list", "--count", target + "..HEAD", cwd=path, check=False) or 0)


def cmd_finish(a, profile, root):
    path = worktree_dir(profile, root) / a.slug
    if not path.exists():
        print("no worktree %s" % path)
        return
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=path, check=False)
    runs = "%s/runs/" % (profile.get("output_dir") or ".autopilot").strip("/")
    # The run's own state changes when it is marked done, after the last push; committing it
    # would start CI again for nothing, so it does not count as unsaved work.
    dirty = [line for line in git("status", "--porcelain", "-uall", cwd=path, check=False).splitlines()
             if not line.split(None, 1)[-1].strip('"').startswith(runs)]
    ahead = unpushed(path)
    if (dirty or ahead) and not a.force:
        raise SystemExit("worktree %s has %s; push it or pass --force" % (
            path, "uncommitted changes" if dirty else "%d unpushed commit(s)" % ahead))
    records, kept = run_folders(profile, root, path, a.slug)
    if records.is_dir() and profile.get("commit_artifacts") is False:
        shutil.rmtree(kept, ignore_errors=True)
        shutil.copytree(records, kept, ignore=shutil.ignore_patterns("tmp"))
    git("worktree", "remove", "--force", str(path), cwd=root)
    if a.delete_branch and branch and branch != "HEAD":
        git("branch", "-D", branch, cwd=root, check=False)
    print("removed %s%s" % (path, " and branch " + branch if a.delete_branch else ""))


def cmd_list(a, profile, root):
    base = worktree_dir(profile, root)
    out = []
    for block in git("worktree", "list", "--porcelain", cwd=root).split("\n\n"):
        fields = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
        wt = Path(fields.get("worktree", ""))
        if base.resolve() in wt.parents:
            out.append({"slug": wt.name, "path": str(wt),
                        "branch": fields.get("branch", "").replace("refs/heads/", ""),
                        "dirty": bool(git("status", "--porcelain", cwd=wt, check=False)),
                        "unpushed": unpushed(wt)})
    emit(out)


def cmd_path(a, profile, root):
    print(worktree_dir(profile, root) / a.slug)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start")
    p.add_argument("slug")
    p.add_argument("--kind", choices=("feat", "fix"), default="feat")
    p.add_argument("--id")
    p.add_argument("--base")
    p.add_argument("--branch")
    p = sub.add_parser("finish")
    p.add_argument("slug")
    p.add_argument("--force", action="store_true")
    p.add_argument("--delete-branch", action="store_true")
    sub.add_parser("list")
    p = sub.add_parser("path")
    p.add_argument("slug")
    a = ap.parse_args()
    if "slug" in a:
        a.slug = slug(a.slug)
    root = main_root()
    profile = load_profile(root, required=a.cmd == "start") or {}
    globals()["cmd_" + a.cmd](a, profile, root)


if __name__ == "__main__":
    main()
