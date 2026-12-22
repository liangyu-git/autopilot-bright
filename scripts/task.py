"""A task's own worktree, so the user's checkout is never touched and runs can go in parallel.

    sh run task.py start <slug> [--kind feat|fix] [--id N] [--base B] [--branch NAME]
                                [--language zh-Hant]  the language the user writes in
    sh run task.py rebase                       in the task's folder: onto the newest base of its run
    sh run task.py finish <slug> [--force] [--delete-branch]
    sh run task.py list
    sh run task.py path <slug>

start makes <worktree_dir>/<slug> on a new branch from origin/<base>, or on the branch when it
already exists, to resume with the base its run was made for (a merged one is refused and a free
name given). It copies the profile's untracked files (worktree_copy, e.g. .env) and runs its
worktree_setup commands there, and prints JSON with the path, the branch, the base and the user's own checkout. finish is called from that checkout: it
never removes the folder the shell stands in, and refuses a worktree with uncommitted or unpushed
work unless --force. rebase stops at a conflict and leaves it to be solved; the same command goes on
after that. A folder that is not a worktree of this clone is never touched.
"""

import argparse
import json
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (common_dir, current_branch, emit, git, load_profile, main_root, read_json, repo_root,  # noqa: E402
                    run_of_branch, slug)
from config import exclude_runs  # noqa: E402
from flight import locked  # noqa: E402
from scan import gh_json  # noqa: E402
from tickets import end, take_up  # noqa: E402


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


def merged(root, profile, name, branch, base):
    """How the branch's work reached the base already (a sentence), or None: it did not, or nobody can tell."""
    tip = git("rev-parse", "--verify", "-q", "refs/heads/" + branch, cwd=root, check=False) or git(
        "ls-remote", "--heads", "origin", "refs/heads/" + branch, cwd=root, check=False).split("\t")[0]
    for pr in gh_json(["pr", "list", "--head", branch, "--state", "merged",
                       "--json", "number,headRefOid,isCrossRepository"], root) or []:
        if pr.get("isCrossRepository"):
            continue  # somebody's fork has a branch of the same name
        head = pr["headRefOid"]
        if tip and tip != head and not git("rev-parse", "--verify", "-q", head + "^{commit}", cwd=root, check=False):
            # It went on after this clone last saw it: "Update branch", or a push from another machine.
            git("fetch", "-q", "origin", "refs/pull/%d/head" % pr["number"], cwd=root, check=False)
        if not tip or tip == head or in_history(root, tip, head):
            return "its pull request #%d was merged" % pr["number"]
    if not tip:
        return None
    target = "origin/" + base
    # A merge commit keeps the commits beside the base's own line; a rebase leaves copies of them. A
    # branch without a commit of its own is neither: it is a start that was cut short.
    if in_history(root, tip, target):
        line = git("rev-list", "--first-parent", target, cwd=root, check=False).split()
        return None if tip in line else "it was merged into " + base
    left = git("cherry", target, tip, cwd=root, check=False).splitlines()
    if left and all(x.startswith("-") for x in left):
        return "its commits are in %s already" % base
    # A squash: one commit in the base that changes what the whole branch changes.
    fork = git("merge-base", target, tip, cwd=root, check=False)
    squashed = fork and git("-c", "user.name=autopilot", "-c", "user.email=autopilot@localhost", "commit-tree",
                            tip + "^{tree}", "-p", fork, "-m", "squashed", cwd=root, check=False)
    if squashed and git("cherry", target, squashed, cwd=root, check=False).startswith("-"):
        return "it was squashed into " + base
    # One that solved a conflict changes something else, but the run's records went with it as they are.
    # They are a branch's last commit: work after them was not merged, or nobody can tell.
    rel = records_path(profile, name)
    mine = git("rev-parse", "--verify", "-q", "%s:%s" % (tip, rel), cwd=root, check=False)
    if mine and mine == git("rev-parse", "--verify", "-q", "%s:%s" % (target, rel), cwd=root, check=False) \
            and git("log", "-1", "--format=%H", tip, "--", rel, cwd=root, check=False) == tip:
        return "%s holds its records as they are" % base
    return None


def in_history(root, commit, target):
    return subprocess.run(["git", "merge-base", "--is-ancestor", commit, target], cwd=str(root),
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def records_path(profile, name):
    return "%s/runs/%s" % ((profile.get("output_dir") or ".autopilot").strip("/"), name)


def recorded(root, profile, name, base):
    """Where the records of an earlier run with this name are, in words, or None."""
    if git("rev-parse", "--verify", "-q", "origin/%s:%s" % (base, records_path(profile, name)), cwd=root, check=False):
        return "%s holds the records of a finished run with that name" % base
    if abandoned(run_folders(profile, root, root, name)[1]) is False:
        return "this machine keeps the records of an earlier run with that name, and its branch is gone"
    return None


def abandoned(kept):
    """Whether kept records are of a run that was stopped before a pull request: a bug nobody could
    reproduce may be tried again. None when nothing is kept."""
    if not kept.is_dir():
        return None
    state = read_json(kept / "run.json") or {}
    return state.get("stage") == "stopped" and not state.get("pr")


def exists(root, branch):
    return bool(git("rev-parse", "--verify", "-q", "refs/heads/" + branch, cwd=root, check=False)
                or git("ls-remote", "--heads", "origin", "refs/heads/" + branch, cwd=root, check=False))


def refuse_merged(a, profile, root, branch, base, path):
    """More work on a merged branch would never reach the base: name a start that is free."""
    why = merged(root, profile, a.slug, branch, base)
    if not why and not path.exists() and not exists(root, branch):
        why = recorded(root, profile, a.slug, base)
    if not why:
        return
    for n in range(2, 1000):
        name, ident = "%s-%d" % (a.slug, n), "%s-%d" % (a.id or a.slug, n)
        other = "%s-%d" % (a.branch, n) if a.branch else branch_name(profile, name, a.kind, ident if a.id else None)
        if not (worktree_dir(profile, root) / name).exists() and not exists(root, other) \
                and not recorded(root, profile, name, base) and not merged(root, profile, name, other, base):
            break
    again = "task.py start " + name + (" --kind fix" if a.kind == "fix" else "") + (
        " --id " + shlex.quote(ident) if a.id else "") + (" --base " + a.base if a.base else "") + (
        " --branch " + other if a.branch else "")
    first = "First, outside that folder: task.py finish %s. Then: " % a.slug if path.exists() else "Start with a free name: "
    raise SystemExit("autopilot did not start %s: %s, so new work on %s would be lost. %s%s"
                     % (a.slug, why, branch, first, again))


def fetch(root, *refs):
    """Fetch from origin. Starts side by side share one clone, and git gives up when another fetch moves the
    same ref, or while another start is making its worktree: a moment later both are over."""
    for wait in (0.2, 0.5, 1, 2, None):
        p = subprocess.run(["git", "fetch", "-q", "origin", *refs], cwd=str(root), stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, universal_newlines=True)
        if p.returncode == 0:
            return
        if wait is None or not re.search(r"cannot lock ref|unable to (create|update)|File exists|bad object worktrees/", p.stderr):
            raise SystemExit("git fetch origin %s failed: %s" % (" ".join(refs), p.stderr.strip()))
        time.sleep(wait)


def refuse_foreign(path, root):
    """A task folder is this clone's own worktree, or it is left alone."""
    if not path.exists() or (path.is_dir() and not any(path.iterdir())):
        return
    top = git("rev-parse", "--show-toplevel", cwd=path, check=False)
    if top and Path(top).resolve() == path.resolve():
        if common_dir(path) == common_dir(root):
            return
        what = "belongs to another repository, %s" % main_root(path)
    else:
        what = "is no worktree, only files that somebody left there"
    raise SystemExit("autopilot does not touch %s: it %s. Move it away when nobody needs it, or give this project "
                     "a folder of its own: config.py write --from profile --set 'worktree_dir=\"~/%s-autopilot-2\"'"
                     % (path, what, root.name))


def late_decisions(kept, records):
    """What was decided after the last commit was kept on this machine: put it back."""
    late, committed = kept / "decisions.md", records / "decisions.md"
    if late.is_file() and committed.is_file():
        text = late.read_text(encoding="utf-8")
        if text.startswith(committed.read_text(encoding="utf-8")):
            committed.write_text(text, encoding="utf-8")


def ready_file(path):
    """In the worktree's own git folder: its files were copied and its setup went through."""
    return Path(path) / git("rev-parse", "--git-dir", cwd=path) / "autopilot-ready"


def prepare(profile, root, path):
    """Copy the untracked files and run the setup commands; again when an earlier start was cut short."""
    if ready_file(path).exists():
        return []
    for rel in profile.get("worktree_copy") or []:
        src = root / rel
        if src.is_file() and not (path / rel).exists():
            (path / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, path / rel)
    setup = []
    for cmd in profile.get("worktree_setup") or []:
        p = subprocess.run(cmd, shell=True, cwd=path, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        setup.append({"run": cmd, "ok": p.returncode == 0, "tail": p.stdout[-800:]})
    if all(s["ok"] for s in setup):
        ready_file(path).write_text("", encoding="utf-8")
    return setup


def catch_up(root, path, branch):
    """Bring in what others pushed to the task's branch: a later push would replace it."""
    if current_branch(path) != branch or not git("symbolic-ref", "-q", "HEAD", cwd=path, check=False):
        return  # in the middle of a rebase: that has to end first
    if not git("ls-remote", "--heads", "origin", "refs/heads/" + branch, cwd=root, check=False):
        return
    fetch(root, "+refs/heads/%s:refs/remotes/origin/%s" % (branch, branch))
    theirs = git("rev-parse", "refs/remotes/origin/" + branch, cwd=root)
    if in_history(path, theirs, "HEAD"):
        return
    if in_history(path, "HEAD", theirs):
        p = subprocess.run(["git", "merge", "-q", "--ff-only", theirs], cwd=str(path), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        if p.returncode:
            raise SystemExit("autopilot did not start: origin has new commits on %s, and changes in %s that are not "
                             "committed are in their way. Commit those, then start again.\n%s"
                             % (branch, path, p.stdout.strip()))
        return
    # Rewritten here and not pushed yet (a rebase onto the base): what origin has was ours, or is here as a copy.
    if theirs in git("reflog", "show", "--format=%H", "refs/heads/" + branch, "--", cwd=root, check=False).split():
        return
    new = git("rev-list", "HEAD.." + theirs, cwd=path).split()
    if git("cherry", "HEAD", theirs, cwd=path, check=False).count("- ") == len(new):
        return
    raise SystemExit("autopilot did not start: %s went on in two places. Only origin has:\n%s\nNothing is lost. Put them "
                     "together in %s: git rebase origin/%s, then start again."
                     % (branch, git("log", "--format=- %s (%an)", "-10", "HEAD.." + theirs, cwd=path), path, branch))


def add_worktree(root, path, branch, base):
    """Make the task's folder. Returns whether the branch was there already."""
    git("worktree", "prune", cwd=root)  # a folder that was deleted by hand still holds its branch
    path.parent.mkdir(parents=True, exist_ok=True)
    local = git("rev-parse", "--verify", "-q", "refs/heads/" + branch, cwd=root, check=False)
    if not local and git("ls-remote", "--heads", "origin", "refs/heads/" + branch, cwd=root, check=False):
        fetch(root, "refs/heads/%s:refs/heads/%s" % (branch, branch))
        local = "fetched"
    if local:
        git("worktree", "add", "-q", str(path), branch, cwd=root)
    else:
        git("worktree", "add", "-q", "--no-track", "-b", branch, str(path), "origin/" + base, cwd=root)
    return bool(local)


def base_of_run(root, profile, name, branch, path):
    """The base the run was made for: a fix of a pull request's bugs goes to that pull request's base."""
    for records in run_folders(profile, root, path, name):
        base = (read_json(records / "run.json") or {}).get("base")
        if base:
            return base
    local = "refs/heads/" + branch
    if not git("rev-parse", "--verify", "-q", local, cwd=root, check=False):
        git("fetch", "-q", "origin", "+%s:refs/remotes/origin/%s" % (local, branch), cwd=root, check=False)
        local = "refs/remotes/origin/" + branch
    try:
        return json.loads(git("show", "%s:%s/run.json" % (local, records_path(profile, name)), cwd=root, check=False)).get("base")
    except (ValueError, AttributeError):
        return None


def cmd_start(a, profile, root):
    branch = a.branch or branch_name(profile, a.slug, a.kind, a.id)
    path = worktree_dir(profile, root) / a.slug
    a.base = a.base or base_of_run(root, profile, a.slug, branch, path)
    base = a.base or profile.get("base_branch") or "main"
    refuse_foreign(path, root)
    from doctor import preflight
    stop, know = preflight(root, dict(profile, base_branch=base), a.language)
    if not stop:
        with locked(common_dir(root) / "autopilot" / "start"):
            fetch(root, base)
        refuse_merged(a, profile, root, branch, base, path)
    is_there = path.exists() and any(path.iterdir())
    if is_there:
        there = current_branch(path)
        if there and there != branch:
            raise SystemExit("autopilot did not start %s: its folder %s belongs to another task, on branch %s. To go on "
                             "with that task add --branch %s; for new work choose another slug" % (
                                 a.slug, path, there, shlex.quote(there)))
    elif stop:
        raise SystemExit("autopilot did not start; nothing was changed.\n- " + "\n- ".join(stop + know)
                         + "\nStop here and tell the user this. Do not start with another base branch or remote "
                           "instead: which one is right is the user's to say.")
    with locked(common_dir(root) / "autopilot" / "start"):
        exclude_runs(profile, root)  # with a shared profile nobody ran config.py write in this clone
        resumed = is_there or add_worktree(root, path, branch, base)
    if not stop:
        catch_up(root, path, branch)
    records, kept = run_folders(profile, root, path, a.slug)
    if kept.is_dir() and resumed:
        if not records.exists():
            shutil.copytree(kept, records)  # feedback on an earlier run starts from its documents
        else:
            late_decisions(kept, records)
    run = take_up(records)
    setup = prepare(profile, root, path)
    # When the work so far is there, what is wrong does not stop it: the run goes as far as it can.
    emit({"path": str(path), "branch": branch, "base": base, "checkout": str(root), "resumed": resumed,
          "run": str(records) if run else None, "stage": run and run["stage"], "setup": setup, "language": a.language, "tell_the_user": stop + know})


def run_folders(profile, root, path, slug):
    """Where a run's records are in its worktree, and where they are kept when git does not."""
    return path / records_path(profile, slug), common_dir(root) / "autopilot" / "runs" / slug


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
            return int(git("rev-list", "--count", sha + "..HEAD", cwd=path))
    target = upstream or ("origin/" + branch)
    if not git("rev-parse", "--verify", "-q", target, cwd=path, check=False):
        return int(git("rev-list", "--count", "HEAD", "--not", "--remotes", cwd=path))
    return int(git("rev-list", "--count", target + "..HEAD", cwd=path))


def changed_files(path):
    return [line.split(None, 1)[-1].strip('"') for line in git(
        "-c", "core.quotePath=false", "status", "--porcelain", "-uall", cwd=path).splitlines()]


def cmd_rebase(a, profile, root):
    path = repo_root()
    if worktree_dir(profile, root).resolve() not in path.resolve().parents:
        raise SystemExit("%s is no task's folder, and autopilot moves no other branch. First, as a command of its own: "
                         "cd into the folder task.py start printed" % path)

    def is_open():
        return any((path / git("rev-parse", "--git-path", name, cwd=path)).exists() for name in ("rebase-merge", "rebase-apply"))
    run = run_of_branch((path / records_path(profile, "x")).parent, current_branch(path))
    base = (read_json(run / "run.json") or {}).get("base") if run else None
    base = base or profile.get("base_branch") or "main"
    if is_open():
        step = ["--continue"]
    else:
        fetch(root, "+refs/heads/%s:refs/remotes/origin/%s" % (base, base))
        step = ["-q", "origin/" + base]
    p = subprocess.run(["git", "-c", "core.editor=true", "rebase", *step], cwd=str(path), stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    if not p.returncode:
        print("%s is on the newest origin/%s; the next push needs --force-with-lease" % (current_branch(path), base))
        return
    if not is_open():
        raise SystemExit("nothing was moved. When files are not committed, commit them first, then again.\n" + p.stdout.strip())
    files = git("diff", "--name-only", "--diff-filter=U", cwd=path).splitlines()
    raise SystemExit("the rebase onto origin/%s stopped%s. Solve it there, `git add` the files, then `task.py rebase` again "
                     "goes on; `git rebase --abort` puts everything back.\n%s"
                     % (base, " at a conflict in " + ", ".join(files) if files else "", p.stdout.strip()))


def cmd_finish(a, profile, root):
    path = worktree_dir(profile, root) / a.slug
    if not path.exists():
        # Deleted by hand: git still lists it, and the Stop hook still holds the session for it.
        git("worktree", "prune", cwd=root)
        end(a.slug)
        print("no worktree %s; nothing is left open for it" % path)
        return
    refuse_foreign(path, root)
    here = Path.cwd().resolve()
    if path.resolve() in (here, *here.parents):
        raise SystemExit("the shell stands in %s, the folder to remove, and could run nothing after that. First, as a "
                         "command of its own: cd %s" % (path, shlex.quote(str(root))))
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=path, check=False)
    records, kept = run_folders(profile, root, path, a.slug)
    # The run's own state changes when it is marked done, after the last push; committing it would start
    # CI again for nothing, so it does not count as unsaved work. Nor does a decision made that late: it
    # is kept on this machine. Anything else of the run (a plan, a story) should have been committed.
    own = records_path(profile, a.slug)
    try:
        changed, ahead = changed_files(path), unpushed(path)
    except SystemExit as e:
        if not a.force:
            raise SystemExit("git cannot tell whether %s holds work that is saved nowhere else, so nothing was removed. Put that "
                             "right, or pass --force to give it up: %s" % (path, e))
        changed, ahead = [own + "/decisions.md"] if records.is_dir() else [], 0  # the records are kept
    dirty = [f for f in changed if f not in (own + "/run.json", own + "/decisions.md")]
    is_late = own + "/decisions.md" in changed
    if ahead and not dirty:
        # GitHub removes a merged branch, and then its commits look as if nobody had them.
        base = profile.get("base_branch") or "main"
        git("fetch", "-q", "origin", base, cwd=root, check=False)
        ahead = 0 if merged(root, profile, a.slug, branch, base) else ahead
    if (dirty or ahead) and not a.force:
        raise SystemExit("worktree %s has %s; push it or pass --force" % (
            path, "changes that are not committed (%s)" % ", ".join(dirty[:5]) if dirty else "%d unpushed commit(s)" % ahead))
    if a.delete_branch:
        shutil.rmtree(kept, ignore_errors=True)  # nothing is left to go on with
    elif records.is_dir() and (is_late or profile.get("commit_artifacts") is False):
        shutil.rmtree(kept, ignore_errors=True)
        shutil.copytree(records, kept, ignore=shutil.ignore_patterns("tmp"))
    git("worktree", "remove", "--force", str(path), cwd=root)
    end(a.slug)
    if a.delete_branch and branch and branch != "HEAD":
        git("branch", "-D", branch, cwd=root, check=False)
    print("removed %s%s" % (path, " and branch " + branch if a.delete_branch else ""))
    if is_late and not a.delete_branch:
        print("decisions made after the last commit are in %s; the pull request should name them" % (kept / "decisions.md"))


def cmd_list(a, profile, root):
    base = worktree_dir(profile, root)
    out = []
    for block in git("worktree", "list", "--porcelain", cwd=root).split("\n\n"):
        fields = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
        wt = Path(fields.get("worktree", ""))
        if base.resolve() in wt.parents and wt.is_dir():
            try:
                dirty, ahead = bool(changed_files(wt)), unpushed(wt)
            except SystemExit:  # git cannot tell; the others are still listed
                dirty = ahead = None
            out.append({"slug": wt.name, "path": str(wt), "branch": fields.get("branch", "").replace("refs/heads/", ""),
                        "dirty": dirty, "unpushed": ahead})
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
    p.add_argument("--language", default="en")
    p = sub.add_parser("finish")
    p.add_argument("slug")
    p.add_argument("--force", action="store_true")
    p.add_argument("--delete-branch", action="store_true")
    sub.add_parser("list")
    sub.add_parser("rebase")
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
