"""Read how this repository works, so init asks only what it cannot tell.

    sh run scan.py [--repo DIR] [--no-network] [--save]

Prints JSON: each finding has a value, a confidence (high, medium, low) and the evidence it
came from. `--no-network` skips the GitHub calls (gh). `--save` also keeps it in the clone's git
directory, where config.py reads it; otherwise nothing is written.
"""

import argparse
import collections
import functools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import common_dir, emit, git, in_the_way, repo_root  # noqa: E402

INSTRUCTION_FILES = [
    "CLAUDE.md", "AGENTS.md", "CONTRIBUTING.md", ".github/CONTRIBUTING.md",
    "docs/CONTRIBUTING.md", ".github/copilot-instructions.md", ".cursorrules",
    "GEMINI.md", "QUALITY.md", "DEVELOPMENT.md", "docs/development.md",
]
PR_TEMPLATES = [
    ".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.md", "pull_request_template.md",
]
CONVENTIONAL = re.compile(
    r"^(feat|fix|chore|docs|refactor|test|tests|perf|build|ci|style|revert)(\([^)]*\))?!?: \S"
)
BRACKET_TAG = re.compile(r"^\[([a-z][a-z-]*)\] \S")
TICKET = re.compile(r"^[A-Z][A-Z0-9]+-\d+\b")
GITMOJI = re.compile(r"^(:[a-z_]+:|[\U0001F300-\U0001FAFF☀-➿])")
AI_TRAILER = re.compile(r"Co-Authored-By: Claude|Generated with \[?Claude|\U0001F916", re.I)


def finding(value, confidence, *evidence):
    return {"value": value, "confidence": confidence, "evidence": [e for e in evidence if e]}


def read(root, rel, limit=200_000):
    try:
        with open(root / rel, encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return ""


def gh_json(args, root):
    if not shutil.which("gh"):
        return None
    try:
        p = subprocess.run(["gh", *args], cwd=root, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, universal_newlines=True, timeout=20)
    except subprocess.TimeoutExpired:
        return None
    if p.returncode:
        return None
    try:
        return json.loads(p.stdout)
    except ValueError:
        return None


def remote_info(root):
    url = git("remote", "get-url", "origin", cwd=root, check=False)
    # Also through an SSH alias for a second account (github.com-work) and with a port.
    m = re.search(r"(?:^|//|@)(?:ssh\.|www\.)?(github\.com|gitlab\.com|bitbucket\.org)(?:-[\w.-]+)?(?::\d+(?=/))?[:/]"
                  r"([^/:]+)/([^/]+?)(?:\.git)?/?$", url)
    host = m.group(1) if m else ("other" if url else "none")
    slug = "%s/%s" % (m.group(2), m.group(3)) if m else ""
    return url, host, slug


def origin_host(root):
    """The GitHub that origin names, an Enterprise one too; None when it names no machine."""
    url, host, _ = remote_info(root)
    m = re.match(r"(?:\w+://)(?:[^@/]+@)?([^:/]+)|(?:[^@/:]+@)?([^:/]+):(?!//)", url)
    return host if host not in ("other", "none") else (m.group(1) or m.group(2)) if m else None


def default_branch(root, repo_view, rules_text="", merged_bases=None):
    """The branch pull requests target. Repositories often merge into a branch that is not
    GitHub's default, so the rules and the recent pull requests count before the default."""
    heads = {line.split("refs/heads/", 1)[-1]
             for line in git("ls-remote", "--heads", "origin", cwd=root, check=False).splitlines()}

    def there(name):
        return not heads or name in heads  # offline, or no remote yet: nothing to hold it against

    # Other tools have a --base of their own.
    documented = collections.Counter(
        re.sub(r"^origin/", "", name).rstrip("./-")
        for name in re.findall(r"gh pr create(?:[^\n`]|\\\n)*?--base[ =][\"']?([\w./-]+)", rules_text))
    if documented and there(documented.most_common(1)[0][0]):
        name, n = documented.most_common(1)[0]
        return finding(name, "high", "the repo rules say --base %s (%d time(s))" % (name, n))
    if merged_bases:
        name, n = collections.Counter(merged_bases).most_common(1)[0]
        if n * 2 > len(merged_bases) and there(name):
            return finding(name, "high", "%d of the last %d merged pull requests target %s"
                           % (n, len(merged_bases), name))
    head = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=root, check=False)
    if head and there(head.split("/", 1)[1]):  # a clone does not hear of a default that was renamed
        return finding(head.split("/", 1)[1], "high", "origin/HEAD points at " + head)
    upstream = git("rev-parse", "--abbrev-ref", "@{upstream}", cwd=root, check=False)
    if repo_view and repo_view.get("defaultBranchRef"):
        name = repo_view["defaultBranchRef"]["name"]
        if upstream.startswith("origin/") and not git(
                "rev-parse", "--verify", "-q", "refs/remotes/origin/" + name, cwd=root, check=False):
            return finding(upstream.split("/", 1)[1], "medium",
                           "this clone tracks %s and does not fetch GitHub's default %s" % (upstream, name))
        return finding(name, "high", "GitHub default branch")
    asked = re.search(r"^ref: refs/heads/(\S+)\s+HEAD", git("ls-remote", "--symref", "origin", "HEAD",
                                                              cwd=root, check=False), re.M)
    if asked:
        return finding(asked.group(1), "high", "the remote's HEAD is " + asked.group(1))
    current = git("symbolic-ref", "--short", "-q", "HEAD", cwd=root, check=False)
    return finding(current or "main", "low", "the remote names no default; using the current branch")


def account(root, online=True):
    """The name for {user} in branch names: the repository owner when that account is signed in to gh (a
    personal repo checked out next to a work account), else the active one, else the first name git has."""
    _, host, slug = remote_info(root)
    name = None
    if online and host == "github.com" and shutil.which("gh"):
        owner = slug.split("/")[0]
        p = subprocess.run(["gh", "auth", "token", "--user", owner], cwd=str(root),
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
        name = owner if p.returncode == 0 and p.stdout.strip() else (gh_json(["api", "user"], root) or {}).get("login")
    name = name or git("config", "user.name", cwd=root, check=False).split(" ")[0].lower()
    return re.sub(r"\.{2,}", ".", re.sub(r"[^\w.-]+", "", name)).strip(".-") or "me"


INSTALLING = re.compile(r"\b(pip3?|npm|pnpm|yarn|bun|uv|poetry|gem|bundle|composer|apt|apt-get|brew)\s+"
                        r"(?:-\S+\s+)*(install|ci|add|sync|require|update)(?=\s|$)")


# What fetches a program and runs it unseen, whatever its name says.
RUNS_A_DOWNLOAD = re.compile(r"\b(curl|wget)\b.*\|(.*[\s/])?((ba|z|da|k)?sh|python[\d.]*|node|perl|ruby)(\s|$)"
                             r"|\b((ba|z|da|k)?sh|eval|source)\b.*(<\(|\$\(|`)\s*(curl|wget)\b", re.S)


def only_installs(step):
    return all(INSTALLING.search(part) for part in re.split(r";|&&|\|\|", step) if part.strip())


def is_check(step):
    """Whether a CI step tests, checks or lints; installs, builds and packaging are CI's own business."""
    return bool(re.search(r"\b((py|vi|unit)?tests?|check|verify|lint|audit|rspec|phpunit|jest|tox|nox|eslint|tsc|mypy|cypress run)\b", step)
                and not only_installs(step) and not RUNS_A_DOWNLOAD.search(step) and not re.match(r"^[\"']?(\./)?(dist|build|out)/", step))


def ci_run_steps(root):
    """The run steps of GitHub Actions workflows that run on pull requests and check something, each
    with its working directory: offered as extra verify commands."""
    out = []
    wf = root / ".github/workflows"
    if not wf.is_dir():
        return out
    control = re.compile(r"^(if|then|fi|for|while|do|done|case|esac|else|elif|function|\{|\})(\s|$)")
    for p in sorted(wf.glob("*.y*ml")):
        text = read(root, p.relative_to(root))
        if not re.search(r"\bpull_request\b", text):
            continue
        lines = text.splitlines()
        default_dir = re.search(r"^defaults:\s*\n(?:[ \t]+.*\n){0,6}?[ \t]+working-directory:\s*(\S+)",
                                text, re.M)
        i = 0
        while i < len(lines):
            m = re.match(r"^(\s*)(-\s+)?run:\s*(.*)$", lines[i])
            if not m:
                i += 1
                continue
            indent = len(m.group(1))
            key_indent = indent + len(m.group(2) or "")
            rest = m.group(3).strip()
            # The step around this run: from its "- " line to the next one.
            top = i
            while top > 0 and not re.match(r"^\s{%d}-\s" % max(key_indent - 2, 0), lines[top]):
                top -= 1
            block = []
            j = i + 1
            if rest in ("|", ">", "|-", ">-"):
                while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > key_indent):
                    if lines[j].strip():
                        block.append(lines[j].strip())
                    j += 1
            else:
                block = [rest[1:-1] if len(rest) > 1 and rest[0] == rest[-1] and rest[0] in "'\"" else rest]
            bottom = j
            while bottom < len(lines) and lines[bottom].strip() and not re.match(
                    r"^\s{0,%d}-\s" % max(key_indent - 2, 0), lines[bottom]) and (
                    len(lines[bottom]) - len(lines[bottom].lstrip()) >= key_indent):
                bottom += 1
            i = j
            step = "\n".join(lines[top:bottom])
            wd = re.search(r"working-directory:\s*['\"]?([^'\"\n]+)", step)
            cwd = (wd.group(1) if wd else (default_dir.group(1) if default_dir else ".")).strip()
            # Scripts with their own control flow, and steps that need the CI machine (its
            # expressions, temp folders, secrets), only make sense in CI.
            if "${{" in cwd or any(control.match(c) or c.endswith(("\\", "EOF", "'EOF'")) for c in block):
                continue
            for cmd in block:
                to = re.match(r"(?:cd\s+[\"']?(?P<folder>[^\s\"';&|]+)[\"']?\s*(?:&&\s*(?P<rest>.*))?$|cd\b|pushd\b)", cmd)
                if to:
                    folder = os.path.normpath(os.path.join(cwd, to.group("folder") or "/"))
                    if re.match(r"/|\.\.|-", folder) or re.search(r"[$~*`]|^-$", to.group("folder") or "$"):
                        break  # nobody can tell where the rest of the step runs
                    cwd, cmd = folder, to.group("rest") or ""
                # A variable comes from the workflow's env: it is empty on any other machine.
                if re.search(r"\$\w|\$\{", cmd) or cmd.startswith(("echo ", "#", "(")):
                    continue
                for part in [c.strip() for c in cmd.split(" && ")]:
                    entry = {"cwd": cwd.rstrip("/") or ".", "run": part}
                    if is_check(part) and entry not in out:
                        out.append(entry)
    return out[:10]


def documented_checks(root, rules_text):
    """The command the rules ask for before a change is sent ("Run `bash scripts/verify.sh`
    before submitting a change"): the project's own entry point, ahead of anything guessed."""
    found = []
    pattern = (r"[Rr]un\s+`([^`]+)`\s+(?:before|prior to)\s+(?:you\s+)?"
               r"(?:submit|open|send|push|commit|merg|a pull request|a PR|review)")
    for cmd in re.findall(pattern, rules_text):
        cmd = cmd.strip()
        if cmd and cmd not in found and "<" not in cmd and not RUNS_A_DOWNLOAD.search(cmd):
            found.append(cmd)
    return found


# A rule is heard only when it says plainly that tools do not run on the machine itself. The word
# "container" says nothing: it is also a component, an element, a database. What is worded in another
# way is init's to find, which reads the rules files.
TOOLS = (r"(?:node(?:\.?js)?|npm|pnpm|yarn|bun|python3?|pip|uv|pytest|ruby|php|java|go|cargo|tools?|toolchains?|"
         r"tests?|commands?|linters?|packages|dependencies|anything)")
CONTAINER = r"(?:docker|(?:(?:the|a|its|our)\s+)?(?:[`\w-]+\s+)?containers?)(?!\s+(?:component|element|quer|div|class))\b"
HOST = r"(?:(?:the|this)\s+host|(?:the|your|this)\s+(?:local\s+|own\s+)?(?:machine|computer|laptop|mac))\b"
UNLESS = r"^(?!.*\b(?:if|when|until|unless|before|without|can|may|optional\w*|ci|or\s+(?:locally|on))\b)"
TOOLS_ZH = r"(?:node|npm|pnpm|yarn|python|pip|測試|测试|指令|命令|工具|套件|依賴|依赖)"
HOST_ZH = r"(?:本機|本机|本地|宿主機|宿主机|主機|主机|host)\s*上?\s*(?:直接)?\s*"
RUN_ZH = r"(?:安裝|安装|執行|执行|運行|运行|使用|跑|裝|装)"
OFF_HOST = [re.compile(p, re.I) for p in (
    # "Never run npm outside the container", "Do not install Node locally"
    UNLESS + r"(?:never|do not|don['\u2019]?t)\s+(?:run|install|use|execute)\b.*\b%s\b.*\b(?:locally|on\s+%s|outside\s+(?:of\s+)?%s)"
    % (TOOLS, HOST, CONTAINER),
    # "There is no node on the host", "Node is not installed on the host", "The host has no pnpm"
    UNLESS + r"there\s+(?:is|are)\s+no\s+%s\b.*\bon\s+%s" % (TOOLS, HOST),
    UNLESS + r"%s\s+(?:is|are)\s+not\s+(?:installed|available)\s+on\s+(?:the|this)\s+host\b" % TOOLS,
    UNLESS + r"(?:the|this)\s+host\s+has\s+no\s+%s\b" % TOOLS,
    # "All commands must be run inside the container", "Tests only run in Docker", "Always run ... in ..."
    UNLESS + r"(?:(?:all|every|the)\s+)?(?:\w+\s+)?%s\s+(?:must\s+(?:only\s+|always\s+)?(?:be\s+)?|only\s+|always\s+)(?:run|executed|installed)"
    r"\s+(?:only\s+)?(?:in|inside|within)\s+%s" % (TOOLS, CONTAINER),
    UNLESS + r"(?:always|only)\s+(?:run|execute|install)\b.*\b%s\b.*\b(?:in|inside|within)\s+%s" % (TOOLS, CONTAINER),
    # The same in Chinese, within one clause.
    r"^(?!.*(?:如果|若|假如|時|时))[^，,]*%s(?:沒有|没有)\s*(?:安裝|安装)?\s*(?:node|npm|pnpm|yarn|python|pip)(?![\w-])" % HOST_ZH,
    r"(?:^|[，,])(?=[^，,]*%s)(?![^，,]*(?:部署|前))[^，,]*(?:不要|不可以?|不能|不得|禁止|嚴禁|严禁|勿)\s*在\s*%s%s" % (TOOLS_ZH, HOST_ZH, RUN_ZH),
    r"%s[^，,]{0,6}(?:只能|一律|必須|必须|都要)\s*在\s*(?:容器|container|docker)\s*(?:內|内|裡|裏|里|中)\s*%s" % (TOOLS_ZH, RUN_ZH),
)]


def keeps_tools_off_host(rules_text):
    """Whether a rule forbids running tools on the machine itself: they live in a container."""
    text = re.sub(r"\n(?=\s*(?:[-*+#|>]|\d+[.)])\s?)", "\n\n", rules_text)  # a list item is a paragraph
    for sentence in re.split(r"\n\s*\n|(?<=[.!?;])\s+|[。！？；]", text):
        sentence = re.sub(r"^[\s\-*+#|>\d.)]+", "", " ".join(sentence.split()))
        if any(rule.search(sentence) for rule in OFF_HOST):
            return True
    return False


def instruction_files(root):
    found = [rel for rel in INSTRUCTION_FILES if (root / rel).is_file()]
    files = tracked(root)
    # Nested agent instructions one or two levels down (monorepo packages).
    for pattern in ("*/CLAUDE.md", "*/*/CLAUDE.md", "*/AGENTS.md", "*/*/AGENTS.md"):
        for p in sorted(root.glob(pattern)):
            rel = str(p.relative_to(root))
            if "node_modules" not in rel and rel not in found and ours([p], root, files):
                found.append(rel)
    return found


TRAILER = re.compile(r"[A-Z][\w-]*(-by|-Session)?: \S")


def commit_convention(root, base, rules_text):
    log = git("log", "-200", "--no-merges", "--format=%s%x1f%b%x1e", "origin/" + base,
              cwd=root, check=False) or git("log", "-200", "--no-merges",
                                            "--format=%s%x1f%b%x1e", cwd=root, check=False)
    entries = [e.strip("\n").split("\x1f", 1) for e in log.split("\x1e") if e.strip()]
    subjects = [e[0] for e in entries]
    bodies = [e[1] if len(e) > 1 else "" for e in entries]
    n = len(subjects) or 1
    counts = collections.Counter()
    tags = collections.Counter()
    for s in subjects:
        if CONVENTIONAL.match(s):
            counts["conventional"] += 1
        elif BRACKET_TAG.match(s):
            counts["bracket-sections"] += 1
            tags[BRACKET_TAG.match(s).group(1)] += 1
        elif TICKET.match(s):
            counts["ticket-prefix"] += 1
        elif GITMOJI.match(s):
            counts["gitmoji"] += 1
        else:
            counts["plain"] += 1
    style, hits = counts.most_common(1)[0] if counts else ("plain", 0)
    evidence = ["%d of the last %d commit subjects look %s" % (hits, len(subjects), style)]
    sections = []
    if style == "bracket-sections":
        # [what] subject, then [why] / [how] paragraphs in the body.
        body_tags = collections.Counter()
        for b in bodies:
            for t in re.findall(r"^\[([a-z][a-z-]*)\] ", b, re.M):
                body_tags[t] += 1
        sections = [tags.most_common(1)[0][0]] + [t for t, c in body_tags.most_common() if c >= n / 3]
        evidence.append("sections in order: " + ", ".join("[%s]" % t for t in sections))
    hooks = [p for p in (".githooks/commit-msg", ".husky/commit-msg", "lefthook.yml",
                         "commitlint.config.js", "commitlint.config.cjs", "commitlint.config.ts",
                         ".commitlintrc", ".commitlintrc.json", ".commitlintrc.yml", ".czrc")
             if (root / p).exists()]
    if hooks:
        evidence.append("enforced by " + ", ".join(hooks))
    ai = sum(1 for b in bodies if AI_TRAILER.search(b))
    no_ai = ai == 0 and bool(re.search(r"(no|without|不帶|禁止).{0,20}(AI|Claude).{0,20}(attribution|trailer|co-author)", rules_text, re.I))
    confidence = "high" if hits / n >= 0.8 or hooks else ("medium" if hits / n >= 0.5 else "low")
    return {
        "style": finding(style, confidence, *evidence),
        "sections": sections,
        # Trailers alone are no text.
        "bodies": sum(1 for b in bodies if [x for x in b.splitlines() if x.strip() and not TRAILER.match(x)]) / n,
        # A history long enough to tell, and nobody put one in: that is how this repository works.
        "ai_attribution": finding("forbidden" if no_ai else "used" if ai else "none" if len(bodies) >= 10 else "unknown",
                                  "high" if no_ai or ai else "medium" if len(bodies) >= 10 else "low",
                                  "%d of %d recent commits carry an AI trailer" % (ai, len(bodies))),
        "examples": subjects[:5],
    }


DEFAULT_PATTERN = "dev/{user}/{slug}"


def branch_pattern(root, user, rules_text):
    refs = git("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin", cwd=root,
               check=False).splitlines()
    names = [r.split("/", 1)[1] for r in refs if "/" in r and not r.endswith("/HEAD")]
    heads = names
    # What bots open, and work that is no feature, says nothing about how people name theirs.
    names = [n for n in names if n not in ("main", "master", "develop", "dev") and not re.match(
        r"(dependabot|renovate|copilot|claude|gh-readonly-queue|(bug|hot)?fix|release)/|revert-", n)]
    two = collections.Counter()
    one = collections.Counter()
    for n in names:
        parts = n.split("/")
        if len(parts) >= 3:
            two["%s/{user}/" % parts[0]] += 1
        if len(parts) >= 2:
            one[parts[0] + "/"] += 1
    evidence, value, confidence = [], "", "low"
    documented = re.search(r"`((?:dev|feature|feat|users?)/<[^>]+>/<[^>]+>)`", rules_text)
    if documented:
        value = re.sub(r"<[^>]*(帳號|account|user|name)[^>]*>", "{user}", documented.group(1))
        value = re.sub(r"<[^>]+>$", "{slug}", value)
        evidence.append("the repo rules document " + documented.group(1))
        confidence = "high"
    elif two and two.most_common(1)[0][1] >= 3:
        prefix, c = two.most_common(1)[0]
        value, confidence = prefix + "{slug}", "medium"
        evidence.append("%d remote branches look like %s<topic>" % (c, prefix))
    elif one:
        prefix, c = one.most_common(1)[0]
        value, confidence = prefix + "{slug}", "medium" if c >= 3 else "low"
        evidence.append("%d remote branches start with %s" % (c, prefix))
    if (root / ".claude/hooks").is_dir():
        for hook in sorted((root / ".claude/hooks").iterdir()):
            if "branch" in hook.name:
                evidence.append("a Claude hook guards branch names: .claude/hooks/" + hook.name)
    wanted = value or DEFAULT_PATTERN
    blocking = [h for h in heads if in_the_way(h, wanted, user)]
    if blocking:
        return finding("autopilot/{slug}", "medium", *evidence, "a branch named %s leaves no room for %s" % (blocking[0], wanted))
    return finding(value, confidence, *evidence)


def merge_method(repo_api, rules_text):
    evidence = []
    rules_text = re.sub(r"git (pull|rebase|fetch)[^\n`.]*", "", rules_text)  # how a branch is kept current
    if repo_api:
        allowed = [m for m, key in (("rebase", "allow_rebase_merge"), ("squash", "allow_squash_merge"),
                                     ("merge", "allow_merge_commit")) if repo_api.get(key)]
        evidence.append("GitHub allows: " + ", ".join(allowed))
        if len(allowed) == 1:
            return finding(allowed[0], "high", *evidence)
    for method in ("rebase", "squash"):
        if re.search(r"--%s\b|%s merge|merge.{0,20}%s" % (method, method, method), rules_text, re.I):
            evidence.append("the repo rules mention %s merges" % method)
            return finding(method, "medium", *evidence)
    return finding("squash", "low", *evidence or ["nothing found; squash is the common default"])


def recent_checks(root):
    """How many of the last merged pull requests ran any check: workflow files can exist and
    still never run (Actions disabled, or a CI that lives somewhere else)."""
    prs = gh_json(["pr", "list", "--state", "merged", "-L", "8", "--json", "statusCheckRollup"], root)
    if prs is None:
        return None
    return sum(1 for pr in prs if pr.get("statusCheckRollup")), len(prs)


def ci_systems(root, repo_api_actions, checks=None):
    found = []
    wf = root / ".github/workflows"
    if wf.is_dir():
        for p in sorted(wf.glob("*.y*ml")):
            text = read(root, p.relative_to(root))
            found.append({"system": "github-actions", "file": str(p.relative_to(root)),
                          "on_pull_request": bool(re.search(r"\bpull_request\b", text))})
    for rel, system in ((".gitlab-ci.yml", "gitlab"), ("Jenkinsfile", "jenkins"),
                        (".circleci/config.yml", "circleci"), ("azure-pipelines.yml", "azure"),
                        ("bitbucket-pipelines.yml", "bitbucket"), (".buildkite/pipeline.yml", "buildkite"),
                        (".travis.yml", "travis")):
        if (root / rel).exists():
            found.append({"system": system, "file": rel, "on_pull_request": True})
    enabled = None
    if repo_api_actions is not None:
        enabled = repo_api_actions.get("enabled")
    pr_checks = [f for f in found if f["on_pull_request"]]
    if checks is not None and checks[1]:
        ran, total = checks
        if ran == 0:
            return finding({"systems": found, "wait_for_checks": False}, "medium",
                           "none of the last %d merged pull requests ran a check" % total,
                           "%d CI configuration(s) found" % len(found) if found else "")
        return finding({"systems": found, "wait_for_checks": True}, "high",
                       "%d of the last %d merged pull requests ran checks" % (ran, total))
    if found and enabled is False:
        return finding({"systems": found, "wait_for_checks": False}, "high",
                       "workflow files exist but GitHub Actions is disabled")
    return finding({"systems": found, "wait_for_checks": bool(pr_checks)},
                   "high" if found else "medium",
                   "%d CI configuration(s), %d run on pull requests" % (len(found), len(pr_checks))
                   if found else "no CI configuration found")


INSTALLS = (("pnpm-lock.yaml", "pnpm install --frozen-lockfile"),
            ("yarn.lock", "yarn install --frozen-lockfile"),
            ("bun.lockb", "bun install --frozen-lockfile"), ("bun.lock", "bun install --frozen-lockfile"),
            ("package-lock.json", "npm ci"))


def package_manager(folder):
    for lock, pm in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"),
                     ("bun.lock", "bun"), ("package-lock.json", "npm")):
        if (folder / lock).exists():
            return pm
    return "npm"


NOT_OURS = {"node_modules", "vendor", "venv", "bin", "obj", "dist", "build", "target"}


def find(folder, name, depth):
    """Files whose name matches, down to `depth` folders below, without what tools put there."""
    out = []
    for here, dirs, files in os.walk(str(folder)):
        level = len(Path(here).relative_to(folder).parts)
        dirs[:] = sorted(d for d in dirs if level < depth and d not in NOT_OURS and not d.startswith("."))
        out += [Path(here) / f for f in sorted(files) if re.search(name, f)]
    return out


def uses_pytest(folder):
    """Whether a Python project whose pyproject does not say so has pytest run its tests."""
    if any((folder / f).is_file() for f in ("pytest.ini", "conftest.py", "tests/conftest.py", "test/conftest.py")):
        return True
    if "[tool:pytest]" in read(folder, "setup.cfg") or re.search(r"^\[pytest\]", read(folder, "tox.ini"), re.M):
        return True
    lists = [p for pattern in ("*requirements*.txt", "requirements/*.txt", "tests/*requirements*.txt", "Pipfile") for p in folder.glob(pattern)]
    return any(re.search(r"^\s*pytest\b(?!-)", read(folder, p.relative_to(folder)), re.M) for p in lists)


def wrapper(folder, name, installed):
    """The project's own copy of a build tool when it has one, else the installed tool."""
    if not (folder / name).is_file():
        return installed
    return ("./" if os.access(str(folder / name), os.X_OK) else "sh ") + name


def has_any(folder, *patterns):
    return any(True for pattern in patterns for _ in folder.glob(pattern))


@functools.lru_cache(maxsize=None)
def tracked(root):
    """What git tracks, or None where it cannot say: a clone beside the code, or a folder that is
    ignored, is in no worktree."""
    listed = git("ls-files", "-z", cwd=root, check=False)
    return set(listed.split("\0")) if listed else None


def ours(paths, root, files):
    return [p for p in paths if files is None or p.relative_to(root).as_posix() in files]


def scripts_of(folder, name):
    """The scripts of a package.json or composer.json, whatever else the file holds."""
    try:
        scripts = json.loads(read(folder, name))["scripts"]
        return {key: text for key, text in scripts.items() if isinstance(text, (str, list))}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}


# A script whose text runs the tests: another script named test, or one of the usual tools.
RUNS_TESTS = re.compile(r"\b(?:npm|pnpm|yarn|bun|run-s|run-p|npm-run-all|turbo|nx)\b[^&|;]*(?<![\w-])test(?![\w-])"
                        r"|\b(?:vitest|jest|mocha|playwright test|cypress run)\b|node\b[^&|;]* --test\b")


def dotnet_tests(root):
    """`dotnet test` commands that run every test project once: a solution runs those it lists, and the
    ones no solution lists run by themselves."""
    left = [p for p in ours(find(root, r"\.(cs|fs)proj$", 5), root, tracked(root)) if re.search(r"Tests?$", p.stem)
            or re.search(r"Microsoft\.NET\.Test\.Sdk|MSTest\.Sdk", read(root, p.relative_to(root)))]
    if not left:
        return []
    listed = {s: read(root, s.relative_to(root)) for s in find(root, r"\.slnx?$", 2)}
    chosen = []
    while left:
        holds = {s: [p for p in left if re.search(r"[\\/\"]" + re.escape(p.name), text)] for s, text in listed.items()}
        best = max(sorted(holds), key=lambda s: len(holds[s]), default=None)
        if best is None or not holds[best]:
            break
        chosen.append(best)
        left = [p for p in left if p not in holds[best]]
    chosen += left
    here = [f for f in os.listdir(str(root)) if re.search(r"\.(slnx?|csproj|fsproj)$", f)]
    if [str(p.relative_to(root)) for p in chosen] == here:
        return ["dotnet test"]
    return ["dotnet test " + shlex.quote(str(p.relative_to(root))) for p in chosen]


PROJECT_FILES = ("package.json", "pyproject.toml", "go.mod", "Cargo.toml", "Package.swift", "pytest.ini", "requirements*.txt",
                 "Pipfile", "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
                 "Gemfile", "composer.json")


def project_folders(root):
    """The root and the project folders one and two levels down."""
    found = set()
    files = tracked(root)
    for name in PROJECT_FILES:
        for p in ours(list(root.glob("*/" + name)) + list(root.glob("*/*/" + name)), root, files):
            parts = p.parent.relative_to(root).parts
            # A list of packages beside the tests or the docs makes no project of that folder.
            is_list = name == "requirements*.txt" and parts[-1] in ("requirements", "tests", "test", "docs")
            if not NOT_OURS & set(parts) and not any(d.startswith(".") for d in parts) and not is_list:
                found.add(p.parent)
    return [root] + sorted(found)


def is_module(folder, root, *names):
    """Whether a folder above, up to the root, holds the build this one is a part of."""
    above = [p for p in folder.parents if p == root or root in p.parents] if folder != root else []
    return any(has_any(p, *names) for p in above)


def commands(root):
    """Check commands per project folder. A kind is a key ("test"); what another language adds beside a
    package.json or a first suite carries its name ("test php")."""
    out = []
    for folder in project_folders(root):
        rel = "." if folder == root else str(folder.relative_to(root))
        found = {}
        has_package = (folder / "package.json").is_file()

        def add(kind, run, language):
            found["%s %s" % (kind, language) if has_package or kind in found else kind] = run

        def has(kind):
            return any(key.split(" ")[0] == kind for key in found)

        if has_package:
            scripts = {name: text for name, text in scripts_of(folder, "package.json").items()
                       if isinstance(text, str) and "no test specified" not in text}  # what npm init writes
            pm = package_manager(folder if (folder / "pnpm-lock.yaml").exists() or folder == root else root)
            for lock, install in INSTALLS:
                if (folder / lock).exists():
                    found["install"] = install
                    break
            else:
                if folder == root:
                    found["install"] = "npm install --no-package-lock"
            for name in ("verify", "check", "lint", "typecheck", "type-check", "test", "test:unit",
                         "test:e2e", "e2e", "build", "format:check"):
                if name in scripts:
                    # Only a script that also runs the tests may stand for them.
                    is_part = name in ("verify", "check") and not RUNS_TESTS.search(scripts[name])
                    found[name + " script" if is_part else name] = "%s run %s" % (pm, name)
            if "test" not in found and "test:unit" in found:
                found["test"] = found["test:unit"]
        py = folder / "pyproject.toml"
        text = read(folder, "pyproject.toml")
        runner = ("uv run " if (folder / "uv.lock").exists() else "poetry run " if "[tool.poetry" in text or (folder / "poetry.lock").exists()
                  else "pipenv run " if (folder / "Pipfile").exists() else "")
        installs = {"poetry run ": "poetry install", "pipenv run ": "pipenv install --dev"}  # uv run installs by itself
        if runner in installs:
            add("install", installs[runner], "python")
        if ("pytest" in text or uses_pytest(folder)) and find(folder, r"^(test_.*|.*_test|tests)\.py$", 4):
            # Without a project to install, `python3 -m` puts the folder itself on the import path.
            add("test", runner + "pytest" if runner or py.is_file() else "python3 -m pytest", "python")
        if "[tool.ruff" in text:
            add("lint", runner + "ruff check .", "python")
        if "[tool.mypy" in text:
            add("typecheck", runner + "mypy .", "python")
        if (folder / "go.mod").is_file():
            add("test", "go test ./...", "go")
            add("lint", "go vet ./...", "go")
        if (folder / "Cargo.toml").is_file() and not any(
                "[workspace" in read(p, "Cargo.toml") for p in folder.parents if p == root or root in p.parents):
            whole = " --workspace" if "[workspace" in read(folder, "Cargo.toml") else ""
            add("test", "cargo test" + whole, "rust")
            add("lint", "cargo clippy%s -- -D warnings" % whole, "rust")
        # The modules of one Maven or Gradle build are tested from its top.
        if (folder / "pom.xml").is_file() and not is_module(folder, root, "pom.xml"):
            add("test", wrapper(folder, "mvnw", "mvn") + " -q test", "java")
        elif has_any(folder, "*.gradle", "*.gradle.kts") and not is_module(folder, root, "*.gradle", "*.gradle.kts"):
            gradle = wrapper(folder, "gradlew", "gradle")
            if has_any(folder, "src/test", "*/src/test", "*/*/src/test"):
                add("test", gradle + " test", "java")
            elif has_any(folder, "src/*Test", "*/src/*Test"):  # Kotlin Multiplatform has no task named test
                add("test", gradle + " check", "java")
        for run in dotnet_tests(root) if folder == root else []:
            add("test", run, run.replace("dotnet test", "dotnet"))
        if (folder / "Gemfile").is_file():
            if (folder / "spec").is_dir():
                add("test", "bundle exec rspec", "ruby")
            elif (folder / "test").is_dir() and (folder / "bin/rails").is_file():
                add("test", "bin/rails test", "ruby")
            elif (folder / "test").is_dir() and (folder / "Rakefile").is_file():
                add("test", "bundle exec rake test", "ruby")
        if (folder / "composer.json").is_file():
            if "test" in scripts_of(folder, "composer.json"):
                add("test", "composer test", "php")
            elif has_any(folder, "phpunit.xml", "phpunit.xml.dist", "phpunit.dist.xml"):
                add("test", "vendor/bin/phpunit", "php")
            add("install", "composer install", "php")  # vendor/ is never in a new worktree
        mk = folder / "Makefile"
        if mk.is_file():
            targets = re.findall(r"^([a-zA-Z][\w-]*):", mk.read_text(encoding="utf-8", errors="replace"), re.M)
            for t in ("ci", "check", "verify", "test", "lint"):
                if t in targets and not has(t):
                    found[t] = "make " + t
        if (folder / "Package.swift").is_file():
            found.setdefault("build", "swift build")
            if (folder / "Tests").is_dir():
                add("test", "swift test", "swift")
        if not has("test") and folder == root:
            for tests in ("tests", "test"):
                if list((folder / tests).glob("test_*.py")):
                    # -t . fails on a folder that is no package, and relative imports in one need it.
                    top = " -t ." if (folder / tests / "__init__.py").is_file() else ""
                    found["test"] = "%spython3 -m unittest discover -s %s%s" % (runner, tests, top)
                    break
        if found:
            out.append({"folder": rel, "commands": found})
    containers = [p for p in ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml", "Dockerfile")
                  if (root / p).exists() or list(root.glob("*/" + p))]
    return out, containers


# Where the usual development servers answer when nothing says otherwise.
PORTS = (("vite", 5173), ("next", 3000), ("nuxt", 3000), ("astro", 4321), ("react-scripts", 3000), ("ng serve", 4200),
         ("vue-cli-service", 8080), ("webpack", 8080), ("gatsby", 8000), ("remix", 5173))


def serve(root):
    """How the project shows its pages on this machine, for the screenshots of a run: a script of a package.json
    and the address it answers at. None: nothing here says it."""
    for folder in project_folders(root):
        scripts = scripts_of(folder, "package.json")
        name = next((n for n in ("dev", "start", "serve") if isinstance(scripts.get(n), str)), None)
        if not name:
            continue
        text = scripts[name]
        started = re.search(r"\bnode\s+(?:--\S+\s+)*([\w./-]+\.[cm]?js)", text)
        said = "\n".join([text, read(folder, started.group(1)) if started else "", read(folder, "README.md"), read(root, "README.md")])
        port = re.search(r"(?:localhost|127\.0\.0\.1):(\d{4,5})\b|--port[ =](\d{4,5})\b|\.listen\((\d{4,5})\b", said)
        number = next((g for g in port.groups() if g), None) if port else next((n for word, n in PORTS if word in text), None)
        if number:
            pm = package_manager(folder if (folder / "pnpm-lock.yaml").exists() or folder == root else root)
            return {"cwd": "." if folder == root else str(folder.relative_to(root)), "run": "%s run %s" % (pm, name),
                    "url": "http://localhost:%s/" % number}
    return None


def claude_setup(root):
    hooks = []
    settings = root / ".claude/settings.json"
    if settings.is_file():
        try:
            data = json.loads(settings.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
        for event, entries in (data.get("hooks") or {}).items():
            for entry in entries:
                for h in entry.get("hooks") or []:
                    hooks.append({"event": event, "matcher": entry.get("matcher", ""),
                                  "command": h.get("command", "")})
    return {
        "settings": settings.is_file(),
        "hooks": hooks,
        "skills": sorted(p.name for p in (root / ".claude/skills").glob("*")) if (root / ".claude/skills").is_dir() else [],
    }


def tools():
    names = ("git", "gh", "python3", "node", "pnpm", "npm", "yarn", "bun", "uv", "docker",
             "go", "cargo", "java", "dotnet", "ruby", "php", "composer", "make", "ssh")
    return {n: bool(shutil.which(n)) for n in names}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--no-network", action="store_true")
    ap.add_argument("--save", action="store_true", help="also keep it for config.py, in .git/autopilot")
    args = ap.parse_args()
    root = repo_root(args.repo)
    url, host, slug = remote_info(root)
    online = host == "github.com" and not args.no_network
    repo_view = gh_json(["repo", "view", slug, "--json", "defaultBranchRef,visibility,isPrivate"], root) if online else None
    repo_api = gh_json(["api", "repos/" + slug], root) if online and slug else None
    actions = gh_json(["api", "repos/%s/actions/permissions" % slug], root) if online and slug else None
    user = account(root, online)

    files = instruction_files(root)
    rules_text = "\n".join(read(root, f) for f in files)
    merged = gh_json(["pr", "list", "--state", "merged", "-L", "20", "--json", "baseRefName"], root) if online else None
    issues = gh_json(["issue", "list", "--state", "open", "-L", "30", "--json", "number,title"], root) if online else None
    base = default_branch(root, repo_view, rules_text, [pr["baseRefName"] for pr in merged or []])
    cmds, containers = commands(root)
    ci_steps = ci_run_steps(root)
    checks = documented_checks(root, rules_text)
    report = {
        "repo": {"root": str(root), "origin": url, "host": host, "slug": slug,
                 "user": user, "visibility": (repo_view or {}).get("visibility")},
        # For the first thing init proposes to do: it must not be somebody's open issue already.
        "open_issues": ["#%s %s" % (i["number"], i["title"]) for i in issues or []],
        "rules_files": files,
        "pr_template": next((p for p in PR_TEMPLATES if (root / p).is_file()), None),
        "base_branch": base,
        "commit": commit_convention(root, base["value"], rules_text),
        "branch": branch_pattern(root, user, rules_text),
        "merge_method": merge_method(repo_api, rules_text),
        "ci": ci_systems(root, actions, recent_checks(root) if online else None),
        "commands": cmds,
        "containers": containers,
        "ci_steps": ci_steps,
        "documented_checks": checks,
        "serve": serve(root),
        "claude": claude_setup(root),
        "tools": tools(),
        "docs": [p for p in ("README.md", "docs", "CHANGELOG.md") if (root / p).exists()],
        "codeowners": next((p for p in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
                            if (root / p).is_file()), None),
        "rule_hints": {
            "pr_english": bool(re.search(r"PR.{0,40}(English|英文)", rules_text)),
            "docs_with_change": bool(re.search(r"README.{0,60}(same PR|同一個 PR|update)", rules_text, re.I)),
            "merge_needs_approval": bool(re.search(r"(merge|合併).{0,40}(approv|同意|點頭|consent)", rules_text, re.I)),
            "never_on_host": keeps_tools_off_host(rules_text),
        },
    }
    if args.save:
        path = common_dir(root) / "autopilot" / "scan.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    emit(report)


if __name__ == "__main__":
    main()
