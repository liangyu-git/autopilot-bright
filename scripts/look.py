"""Look at a page the project serves on this machine, with the browser that is here.

    sh run look.py find                     the browser that would be used, or "none"
    sh run look.py up URL [--seconds 60]    wait until the page answers; exit 1 when it does not
    sh run look.py shot URL|FILE OUT.png [--width 1280] [--height 800] [--script FILE]
                                            a picture of the page. With --script: a file of JavaScript to run in
                                            the page first (type into a field, open a menu). Never in the command
                                            itself: Claude Code asks a person where a quote follows a `{`

It is one command for what would otherwise be a search for browsers, curl and a script of the run's own, none of
which a permission rule can cover narrowly. So it goes no further than that: only pages on this machine and files
of this checkout, only pictures inside the checkout, a browser profile that is thrown away.
"""

import argparse
import base64
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import repo_root  # noqa: E402

NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser", "chrome")
APPS = ("Google Chrome.app/Contents/MacOS/Google Chrome", "Chromium.app/Contents/MacOS/Chromium",
        "Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Brave Browser.app/Contents/MacOS/Brave Browser")
# What Playwright and Puppeteer download for a project.
CACHES = (".cache/ms-playwright", "Library/Caches/ms-playwright", ".cache/puppeteer")
IN_CACHE = ("chrome-linux*/chrome", "chrome-headless-shell-*/chrome-headless-shell",
            "chrome-mac*/*.app/Contents/MacOS/*", "chrome-linux*/headless_shell")
HERE = ("localhost", "127.0.0.1", "::1")
PATIENCE = 30


def browser():
    if os.name == "nt":
        return None  # the pipe below needs file numbers that Windows does not hand on
    for name in NAMES:
        if shutil.which(name):
            return shutil.which(name)
    for app in APPS:
        for folder in (Path("/Applications"), Path.home() / "Applications"):
            if (folder / app).is_file():
                return str(folder / app)
    for cache in CACHES:
        for inner in IN_CACHE:
            for found in sorted((Path.home() / cache).glob("**/" + inner), reverse=True):
                if found.is_file() and os.access(str(found), os.X_OK):
                    return str(found)
    return None


def address(text):
    """A page on this machine, or a file of this checkout, as an address."""
    parts = urllib.parse.urlsplit(text)
    if parts.scheme in ("http", "https"):
        if parts.hostname not in HERE and not (parts.hostname or "").endswith(".localhost"):
            raise SystemExit("look.py opens only pages on this machine (localhost), not " + (parts.hostname or text))
        return text
    path = inside(text)
    if not path.is_file():
        raise SystemExit("no such file: %s" % path)
    return path.as_uri()


def inside(text):
    root, path = repo_root().resolve(), Path(text).resolve()
    if root != path and root not in path.parents:
        raise SystemExit("%s is outside this checkout, %s" % (path, root))
    return path


def is_up(url, seconds):
    """The status the page answers with, or None when it does not in time."""
    end = time.monotonic() + seconds
    while True:
        try:
            with urllib.request.urlopen(url, timeout=5) as reply:
                return reply.status
        except urllib.error.HTTPError as e:
            return e.code
        except (OSError, ValueError):
            if time.monotonic() > end:
                return None
            time.sleep(0.5)


class Page:
    """A browser without a window, spoken to over a pipe (--remote-debugging-pipe): no port, no package."""

    def __init__(self, program, folder):
        import fcntl
        ours_in, theirs_out = os.pipe()
        theirs_in, ours_out = os.pipe()
        # Out of the way of 3 and 4, where the browser expects them.
        high = [fcntl.fcntl(fd, fcntl.F_DUPFD, 20) for fd in (theirs_in, theirs_out)]

        def place():
            os.dup2(high[0], 3)
            os.dup2(high[1], 4)
        args = [program, "--headless=new", "--remote-debugging-pipe", "--user-data-dir=" + folder, "--no-first-run",
                "--no-default-browser-check", "--disable-extensions", "--disable-gpu", "--hide-scrollbars",
                "--use-mock-keychain", "--password-store=basic", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.insert(1, "--no-sandbox")  # in a container as root it does not start otherwise
        self.log = open(os.path.join(folder, "browser.log"), "wb")
        self.process = subprocess.Popen(args, preexec_fn=place, pass_fds=(3, 4), stdin=subprocess.DEVNULL,
                                        stdout=self.log, stderr=self.log)
        for fd in (theirs_in, theirs_out, *high):
            os.close(fd)
        self.read_from, self.write_to = ours_in, ours_out
        self.buffer, self.count, self.session, self.events = b"", 0, None, []
        target = self.call("Target.createTarget", url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.call("Page.enable")

    def message(self, end):
        while b"\0" not in self.buffer:
            ready = select.select([self.read_from], [], [], max(0, end - time.monotonic()))[0]
            data = os.read(self.read_from, 1 << 20) if ready else b""
            if not data:
                raise SystemExit("the browser %s" % ("closed" if ready else "gave no answer within %d seconds" % PATIENCE))
            self.buffer += data
        text, self.buffer = self.buffer.split(b"\0", 1)
        return json.loads(text.decode("utf-8"))

    def call(self, method, **params):
        self.count += 1
        data = {"id": self.count, "method": method, "params": params}
        if self.session:
            data["sessionId"] = self.session
        os.write(self.write_to, json.dumps(data).encode("utf-8") + b"\0")
        end = time.monotonic() + PATIENCE
        while True:
            reply = self.message(end)
            if reply.get("id") == self.count:
                if "error" in reply:
                    raise SystemExit("the browser refused %s: %s" % (method, reply["error"].get("message")))
                return reply["result"]
            self.events.append(reply.get("method"))

    def open(self, url):
        self.events = []
        failed = self.call("Page.navigate", url=url).get("errorText")
        if failed:
            raise SystemExit("the page did not open: %s (%s)" % (url, failed))
        end = time.monotonic() + PATIENCE
        while "Page.loadEventFired" not in self.events:
            self.events.append(self.message(end).get("method"))

    def run(self, script):
        reply = self.call("Runtime.evaluate", expression="(async () => {%s\n})()" % script, awaitPromise=True, userGesture=True)
        if reply.get("exceptionDetails"):
            thrown = reply["exceptionDetails"]
            raise SystemExit("the script failed in the page: %s" % ((thrown.get("exception") or {}).get("description")
                                                                    or thrown.get("text")))

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        for fd in (self.read_from, self.write_to):
            os.close(fd)
        self.log.close()


def shot(program, url, out, width, height, script):
    folder = tempfile.mkdtemp(prefix="autopilot-look-")
    page = None
    try:
        page = Page(program, folder)
        page.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=width < 600)
        page.open(url)
        page.run("await new Promise(done => setTimeout(done, 500));")
        if script:
            page.run(script)
            page.run("await new Promise(done => setTimeout(done, 700));")
        data = page.call("Page.captureScreenshot", format="png")["data"]
    finally:
        if page:
            page.close()
        shutil.rmtree(folder, ignore_errors=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(base64.b64decode(data))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("find")
    p = sub.add_parser("up")
    p.add_argument("url")
    p.add_argument("--seconds", type=float, default=60)
    p = sub.add_parser("shot")
    p.add_argument("page")
    p.add_argument("out")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--script", type=Path, help="a file with JavaScript to run in the page before the picture")
    a = ap.parse_args()
    if a.cmd == "find":
        print(browser() or "none: no Chrome, Chromium, Edge or Brave on this machine")
    elif a.cmd == "up":
        status = is_up(address(a.url), a.seconds)
        print("%s answers with %s" % (a.url, status) if status else "%s does not answer after %g seconds" % (a.url, a.seconds))
        sys.exit(0 if status else 1)
    else:
        url, out = address(a.page), inside(a.out)
        if out.suffix.lower() != ".png":
            raise SystemExit("the picture is a .png file, not " + out.name)
        program = browser()
        if not program:
            raise SystemExit("no picture: there is no Chrome, Chromium, Edge or Brave on this machine. Say so in the pull request")
        if a.script and not a.script.is_file():
            raise SystemExit("there is no file %s" % a.script)
        shot(program, url, out, a.width, a.height, a.script.read_text(encoding="utf-8") if a.script else "")
        print("%s (%d x %d)" % (out, a.width, a.height))


if __name__ == "__main__":
    main()
