"""Wait for a pull request's checks on the commit that is checked out here.

    sh run checks.py <pr> [--minutes N]

Run it in the background: it may take as long as the CI does. It waits for the first check to appear
(right after a push there is none), then until all are through, or one has failed. Exit code:

    0  every check passed
    1  a check failed; its name and link are printed
    3  no check appeared: this repository runs none for this pull request
    4  still running after --minutes (the profile's ci.timeout_minutes)
    5  GitHub cannot be asked, or the pull request is not at this commit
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
    """(the pull request's head, its checks, what went wrong)"""
    try:
        p = subprocess.run(["gh", "pr", "view", pr, "--json", "headRefOid,statusCheckRollup"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
        if p.returncode:
            return None, [], p.stderr.strip()
        data = json.loads(p.stdout)
        return data["headRefOid"], data.get("statusCheckRollup") or [], ""
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return None, [], str(e)


def read(rollup):
    """[(name, passed | failed | waiting, how it ended, link)], a check that was run again only once."""
    latest = {}
    for c in rollup:
        if c.get("__typename") == "StatusContext":
            name, end, link = c.get("context") or "", c.get("state") or "", c.get("targetUrl") or ""
            state = "waiting" if end in WAITING else "passed" if end in PASSED else "failed"
            key, started = name, c.get("startedAt") or ""
        else:
            name = " / ".join(x for x in (c.get("workflowName"), c.get("name")) if x)
            end, link = c.get("conclusion") or "", c.get("detailsUrl") or ""
            state = "waiting" if c.get("status") != "COMPLETED" else "passed" if end in PASSED else "failed"
            # Two workflows may share a name; a second attempt has the same run.
            run = re.search(r"/actions/runs/(\d+)", link)
            key, started = (name, run.group(1) if run else ""), c.get("startedAt") or ""
        if key not in latest or started >= latest[key][0]:
            latest[key] = (started, (name, state, end.lower(), link))
    return [check for _, check in latest.values()]


def wait(pr, head, minutes, first, every):
    began = time.monotonic()
    seen, through, trouble = False, None, ""
    while True:
        there, rollup, error = look(pr)
        checks = read(rollup) if there == head else []
        if error:
            trouble = "GitHub cannot be asked: " + error
        elif there != head:
            trouble = "pull request #%s is at %s, not at %s that is checked out here: push first" % (
                pr, there[:9], head[:9])
        else:
            trouble = ""
        if seen and there and there != head:
            return 5, trouble  # somebody pushed while this was waiting
        failed = [c for c in checks if c[1] == "failed"]
        if failed:
            return 1, "\n".join("%s: %s %s" % (name, end, link) for name, _, end, link in failed)
        if checks:
            seen = True
            waiting = [c[0] for c in checks if c[1] == "waiting"]
            # A second workflow may start late: all through counts when it holds for another look.
            if not waiting and through == len(checks):
                return 0, "%d checks passed on %s" % (len(checks), head[:9])
            through = None if waiting else len(checks)
        spent = (time.monotonic() - began) / 60
        if not seen and spent > first:
            return (5, trouble) if trouble else (3, "no check appeared within %g minutes" % first)
        if spent > minutes:
            return (5, trouble) if trouble else (4, "still running after %g minutes: %s" % (
                minutes, ", ".join(waiting) or "the last look"))
        time.sleep(every)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pr")
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--first", type=float, default=3, help="minutes until the first check must be there")
    ap.add_argument("--every", type=float, default=15, help="seconds between two looks")
    a = ap.parse_args()
    ci = (load_profile(required=False) or {}).get("ci") or {}
    code, text = wait(a.pr.lstrip("#"), git("rev-parse", "HEAD"), a.minutes or ci.get("timeout_minutes") or 90,
                      a.first, a.every)
    print(text)
    sys.exit(code)


if __name__ == "__main__":
    main()
