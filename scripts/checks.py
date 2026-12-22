"""Wait for a pull request's checks on the commit that is checked out here.

    sh run checks.py <pr> [--minutes N]

Run it in the background: it may take as long as the CI does. Right after a push there is no check, and
the first ones there may be quick ones, minutes before the real CI. So "passed" means: all are through,
and nothing new came for a while. A failure ends it at once. Exit code:

    0  every check passed
    1  a check failed; its name and link are printed
    3  no check appeared
    4  still running after --minutes (the profile's ci.timeout_minutes)
    5  it could not find out: GitHub cannot be asked, the pull request is not at this commit, ...
    6  the pull request conflicts with its base branch, and GitHub runs no workflow for it
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import git, load_profile  # noqa: E402

PASSED = ("SUCCESS", "SKIPPED", "NEUTRAL")
WAITING = ("PENDING", "EXPECTED")


def look(pr):
    """(the pull request's head, its checks, whether it conflicts with its base, what went wrong)"""
    try:
        p = subprocess.run(["gh", "pr", "view", pr, "--json", "headRefOid,statusCheckRollup,mergeable,mergeStateStatus"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        if p.returncode:
            return None, [], False, p.stderr.strip()
        data = json.loads(p.stdout)
        conflicts = data.get("mergeable") == "CONFLICTING" or data.get("mergeStateStatus") == "DIRTY"
        return data["headRefOid"], data.get("statusCheckRollup") or [], conflicts, ""
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return None, [], False, str(e)


def read(rollup):
    """[(name, passed | failed | cancelled | waiting, how it ended, link)]: the last attempt of each check.
    A run that a newer one of the same workflow replaced is cancelled, and says nothing about the commit."""
    latest = {}
    for c in rollup:
        if c.get("__typename") == "StatusContext":
            name, end, link = c.get("context") or "", c.get("state") or "", c.get("targetUrl") or ""
            state = "waiting" if end in WAITING else "passed" if end in PASSED else "failed"
            key, started = name, c.get("startedAt") or ""
        else:
            name = " / ".join(x for x in (c.get("workflowName"), c.get("name")) if x)
            end, link = c.get("conclusion") or "", c.get("detailsUrl") or ""
            state = "waiting" if c.get("status") != "COMPLETED" else "passed" if end in PASSED else (
                "cancelled" if end == "CANCELLED" else "failed")
            # Two workflows may share a name; a second attempt has the same run.
            run = re.search(r"/actions/runs/(\d+)", link)
            key, started = (name, run.group(1) if run else ""), c.get("startedAt") or ""
        if key not in latest or started >= latest[key][0]:
            latest[key] = (started, (name, state, end.lower(), link))
    newest = {}
    for started, check in latest.values():
        newest[check[0]] = max(started, newest.get(check[0], ""))
    return [check for started, check in latest.values() if check[1] != "cancelled" or started == newest[check[0]]]


def wait(pr, head, minutes, first, quiet, every):
    """(exit code, what to say). `first`: minutes until the first check must be there; `quiet`: minutes
    without any change after which nothing new is expected."""
    began = changed = time.monotonic()
    first = min(first, minutes)
    seen, before, conflicted = False, None, False
    while True:
        there, rollup, conflicts, error = look(pr)
        checks = read(rollup) if there == head else []
        trouble = ""
        if error:
            trouble = "GitHub cannot be asked: " + error
        elif there != head:
            trouble = "pull request #%s is at %s, not at %s that is checked out here: push first" % (
                pr, there[:9], head[:9])
            if seen:
                return 5, trouble  # somebody pushed while this was waiting
        elif conflicts and conflicted:
            return 6, "pull request #%s conflicts with its base branch: rebase, solve it, push, wait again" % pr
        else:
            conflicted = conflicts  # right after a push GitHub may still speak of the commit before
        now = time.monotonic()
        if not trouble and checks != before:
            before, changed = checks, now
        failed = [c for c in checks if c[1] == "failed"]
        waiting = [c[0] for c in checks if c[1] == "waiting"]
        spent, calm = (now - began) / 60, (now - changed) / 60 >= quiet
        seen = seen or bool(checks)
        if checks and not waiting and spent >= first and calm:
            failed = failed or [c for c in checks if c[1] == "cancelled"]
            if not failed:
                return 0, "%d checks passed on %s" % (len(checks), head[:9])
        if failed:
            return 1, "\n".join("%s: %s %s" % (name, end, link) for name, _, end, link in failed)
        if not seen and spent > first:
            return (5, trouble) if trouble else (3, "no check appeared within %g minutes" % first)
        if spent > minutes:
            return (5, trouble) if trouble else (4, "still running after %g minutes: %s" % (
                minutes, ", ".join(waiting) or "all through, but only just"))
        time.sleep(every)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pr")
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--first", type=float, default=3, help="minutes until the first check must be there")
    ap.add_argument("--quiet", type=float, default=2.5, help="minutes without a change before all through counts")
    ap.add_argument("--every", type=float, default=15, help="seconds between two looks")
    a = ap.parse_args()
    try:
        ci = (load_profile(required=False) or {}).get("ci") or {}
        code, text = wait(a.pr.lstrip("#"), git("rev-parse", "HEAD"), a.minutes or ci.get("timeout_minutes") or 90,
                          a.first, a.quiet, a.every)
    except (Exception, SystemExit) as e:  # exit code 1 means a failed check, nothing else
        code, text = 5, "checks.py could not go on: %s" % (e if isinstance(e, SystemExit) else repr(e))
    print(text)
    sys.exit(code)


if __name__ == "__main__":
    main()
