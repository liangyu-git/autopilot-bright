"""Everything people wrote on a pull request, as JSON: reviews, the conversation, comments on single lines.

    sh run comments.py <pr>

`gh pr view` leaves the comments on lines out. This only reads (GET), so it needs no permission rule of
its own. Oldest first. `outdated`: the code under a comment changed since; `line` is then the line it was
written on. GitHub's REST API does not tell whether a thread is resolved. When a part cannot be read it
prints what went wrong and nothing else: half the feedback would look like all of it.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import emit  # noqa: E402
from scan import origin_host  # noqa: E402


def pages(text):
    """The entries of every page: newer versions of gh print one list, older ones a list for each page."""
    out, decoder = [], json.JSONDecoder()
    text = text.strip()
    while text:
        page, end = decoder.raw_decode(text)
        out += page
        text = text[end:].lstrip()
    return out


def read(path, host):
    try:
        # gh fills in {owner} and {repo} from the repository it runs in, but asks github.com when no host is named.
        p = subprocess.run(["gh", "api", *(["--hostname", host] if host else []), "--method", "GET", "--paginate", "repos/{owner}/{repo}/%s?per_page=100" % path],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)
        if p.returncode == 0:
            return pages(p.stdout)
        why = p.stderr.strip()
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        why = str(e)
    raise SystemExit("gh could not read %s: %s" % (path, why))


def entry(item, when="created_at", **more):
    return dict({"author": (item.get("user") or {}).get("login"), "at": item.get(when), "body": item.get("body") or "",
                 "url": item.get("html_url")}, **more)


def in_order(entries):
    return sorted(entries, key=lambda e: e["at"])


def number(text):
    m = re.fullmatch(r"#?(\d+)", text)
    if not m:
        raise argparse.ArgumentTypeError("the number of a pull request of this repository, not %r" % text)
    return m.group(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pr", type=number)
    pr = ap.parse_args().pr
    host = origin_host(None)
    reviews, talk, lines = [read(path % pr, host) for path in ("pulls/%s/reviews", "issues/%s/comments", "pulls/%s/comments")]
    emit({
        # A review without a date is a draft that only its author sees.
        "reviews": in_order(entry(r, "submitted_at", state=r.get("state")) for r in reviews if r.get("submitted_at")),
        "comments": in_order(entry(c) for c in talk),
        "line_comments": in_order(entry(
            c, id=c.get("id"), in_reply_to=c.get("in_reply_to_id"), path=c.get("path"),
            line=c.get("line") or c.get("original_line"),
            # A comment on a whole file has no line, and that is not outdated.
            outdated=c.get("line") is None and c.get("original_line") is not None) for c in lines),
    })


if __name__ == "__main__":
    main()
