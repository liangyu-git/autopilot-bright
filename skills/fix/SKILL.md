---
name: fix
description: Fixes a list of bugs with nobody at the computer, one branch and one draft pull request per bug - QA reproduces each bug with a failing test and finds the root cause, the developer fixes it at the cause, the reviewer reviews it, the fix is verified and CI-checked. Input can be GitHub issue links or numbers, an issue label or search, a pull request that adds bug documents, a Markdown bug list, or one bug described in words. Run it again on the same input to pick up new bugs and to address review comments on the fix pull requests. Use when the user says "fix these bugs", "autopilot fix", "rerun the bug fixes", or gives a bug list.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Fix: one pull request per bug

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`.
With the Read tool, each path written out (a shell variable would wait for a click), read `{refs}/rules.md` first and check that this is the right place (its first section), then `{refs}/team.md`,
`{refs}/unattended.md` and `{refs}/review.md`. Prefix messages with the role speaking; the
default voice here is QA (`🐞 QA: ...`) and the developer.

## 1. Collect the bugs

From the input:
- **Issue links or numbers**: `gh issue view <n> --json number,title,body,labels,comments,url,state`.
- **A label or search** (e.g. `label:bug`, "open bugs in the checkout"): `gh issue list --state open --search "<query>" --json
  number,title,url -L 50`, then view each.
- **A pull request that adds bug documents**: `gh pr view <n> --json files,headRefName,baseRefName,body`, `git fetch origin
  <head>`, read each file with `git show origin/<head>:<path>`. Its base is the base for the fixes, unless the user names another.
- **A Markdown file**: read it. **Words**: one bug.

For each bug keep: an id (the issue number, the document's own id, or a short slug), title,
steps, expected and actual result, severity, evidence (screenshots, logs), the requirement it
breaks when given. Out of scope, listed in the report as skipped: closed issues, and items marked
not a bug, duplicate, won't fix, or "found, not filed".

**Rerun.** For each bug look for its branch's pull request:
`gh pr list --head <fix branch> --state all --json number,state,isDraft,reviewDecision,reviewRequests,url`, for an open one
`sh {scripts}/run comments.py <n>` (reviews, comments, comments on single lines), and once `sh {scripts}/run task.py list`:
a bug whose task is there keeps its slug and its id (rules, "The slug")
(when `gh` cannot open the repository, `git ls-remote --heads origin refs/heads/<fix branch>` tells whether
the branch exists).
- merged or closed: skip;
- open, but its run did not get to the end: it is still a draft (that says nothing with `pr.draft` `"keep"`), or its task folder
  is still in the list (a
  finished run leaves none), or with `pr.draft` false its Verification section says that CI did not pass. Step 3.1, then go
  on from the run's stage; at stage `change`, with what was still open (often only CI: step 3.8);
- open, with review comments or "changes requested", and nobody left in `reviewRequests`:
  address the review (step 4);
- open and waiting for review: leave it;
- none, but `<git common dir>/autopilot/runs/fix-<id>/bug.md` says that it could not be reproduced: skip it, with what is missing,
  unless the issue says something new since;
- none: fix it (steps 2 to 3).

## 2. Plan the work

Ask now, for all the bugs at once, for what only the user can allow (rules §6): they are still there. Nothing of that kind:
no question. Each run that uses a yes records it.

With two or more bugs to work on, name them first, so the user sees the whole way above their
status line (ids as in `fix-<id>`, the id as the tracker writes it; the scripts make one spelling of it; a short name of a few
words in the user's language):
`sh {scripts}/run tickets.py route --language <the user's> --stdin (stop: fix-<id>=<short name>, one line per bug)`

**One bug**: fix it yourself, with a subagent only for the review. **More**: one subagent per bug for steps 3.2 to 3.5, and
you are the conductor: the review, the pull request and CI (3.6 to 3.8) are yours for every bug. Group the bugs by the area of
code they are in: bugs of one area are fixed one after another (the next
subagent starts when the report of the last is in), different areas side by side, at most three subagents at a time so
verification does not starve the machine.

For each bug, always from its own folder (rules §2, "Where a subagent works"):

1. step 3.1: `task.py start`, `cd <path>` as a command of its own, `tickets.py new`; start its subagent while you stand there; then
   the next bug that may start now, the same way.
2. Its report is in: `cd <path>` again, for you may stand in another bug's folder by now. Write the diff and start the reviewer
   (3.6), then take the next report, or end the turn.
3. The review is in: `cd <path>` again. Fix what is real yourself, verify, push, open the pull request (3.7), start the wait for
   CI (3.8).

Finish what belongs to one bug before you `cd` to the next, and name the run in every `tickets.py` call: `stage --run fix-<id> ...`
refuses when you stand in the wrong folder.

Give the subagent what rules §2 lists, and: this file's steps 3.2 to 3.5 (or 4.2 and the fixes of 4.3), `{refs}/unattended.md`, its
branch and base, its bug. It ends with the fix pushed, starts no subagent of its own, and returns the cause with its file and line, the
test and that it failed before the fix, the checks with their results, and its decisions. Step 5 starts when every bug is through.

## 3. Fix one bug

1. `sh {scripts}/run task.py start fix-<id> --kind fix --id <id> --language <the language the user writes in>`, with
   `--base <base>` when the fixes go to another base than the profile's (step 1); `cd <path>` as a command of its own.
   When the answer names a `run`: go on with that one (rules, "The run"). Otherwise `sh {scripts}/run tickets.py new --slug
   fix-<id> --mode fix --language <the language the user writes in> --branch <branch> --base <base> --stdin (request: bug title
   and link)`
2. **Reproduce** (QA): write a test that fails because of the bug, in the style of the
   neighbouring tests. When no test can reach it (pure layout, an external service), write the
   exact reproduction steps and the check that shows it, and say so in the PR. Cannot reproduce:
   write what was tried and what is missing into `bug.md`, open no fix pull request,
   `tickets.py stage stopped --note "could not reproduce"`, remove the worktree with
   `task.py finish fix-<id> --force --delete-branch`, `cd <checkout>` (rules §7; nothing is pushed; `bug.md` is kept on this machine), and list it in the
   report: "could not reproduce #5; the issue stays open. To go on it needs <what to ask the reporter>. What was tried stands in
   <the path of `bug.md` that `finish` printed>".
3. **Root cause** (QA): the symptom is not the cause. Read the code path; use `git log -S` /
   `git blame` to find when it broke. Write the cause, with the file and line, into the run
   folder's `bug.md`; commit it; `tickets.py stage fix --stdin (next: Fix <the cause> in <file>)`.
4. **Decide** only when the fix needs a choice: the owner decides (team.md) and logs it. Where
   the bug report or its requirement gives the text to show, use that text word for word.
5. **Fix** (dev): at the root cause; shared code may change when that is where the cause is
   (logged as the architect's decision). The failing test now passes; run the verify
   entries for the touched folders; commit in the profile's format (the conventional style uses
   `fix(<scope>): ...`); push `git push -q -u origin HEAD:<branch>`.
6. **Review**: `tickets.py stage review --next "Open the pull request"`, then `{refs}/review.md` on the branch. Fix what is real, verify again, push.
7. **Pull request**: `tickets.py stage pr --next "Open the pull request, then CI"`, commit the run folder, push: the last
   commit (rules §2). Then the body from `{refs}/templates/pr-body.md` with the **Bug** and **Root cause**
   sections (for a fix of a few lines both stand in the Summary) and before/after screenshots for visible bugs. When the bug is an issue of this
   repository, the body says `Fixes #<n>` (it closes when someone merges). Title (rules §4): the bug in a
   few words, e.g. `Fix checkout total when a coupon is removed (autopilot)`, or `fix(checkout): ...` where commits here
   look like that. The other bugs of this list have no place in it.
   `gh pr create --draft --base <base> --head <branch> --title '...' --body-file <file>`,
   then `tickets.py stage pr --pr <n> --next "Run CI on the final head of #<n>"` (local, not committed).
8. **CI**, by the conductor: `cd <path>`, then as `quick` step 9 (several pull requests: start one wait for each,
   then end the turn); then `task.py finish fix-<id>`, `cd <checkout>` (rules §7).
   A subagent that could not reproduce its bug stops at `stage stopped`, and you finish it as in 3.2.

## 4. Address a review on a fix pull request

1. Step 3.1 reopens the branch with its run, now at stage `change`, and its own base. Then
   `sh {scripts}/run task.py rebase`.
2. Read every review and comment, those on single lines too: `sh {scripts}/run comments.py <n>`, and
   `gh pr diff <n>`. Weigh them as rules §3 says. Each point: fix it, or answer why not (the owner decides, logged).
3. Verify, review the new commits, `tickets.py stage pr --pr <n> --next "Answer the review of #<n>, then CI"`, commit the run
   folder, push, then one `gh pr comment <n> --body-file <file>` listing
   each point and what was done. Never resolve or dismiss a review yourself. CI again (step 3.8).

## 5. Report

With a route: `sh {scripts}/run tickets.py land`, once every bug is dealt with.

With two or more fixes, check that they merge together: for each pair,
`git merge-tree --write-tree origin/<fix branch> origin/<other fix branch>` (exit code 1: they
conflict; git before 2.38 has no such command, then skip it). For a conflict that only comes from
where a test was added, move the test; otherwise say in the report which one to merge first.

Rules §8, with one table: bug, pull request, status (fixed / review addressed / waiting
for review / could not reproduce / skipped and why), root cause in a few words. Then the
decisions of the runs worked on this time that wait for the user, then which pull requests are ready to merge, as the merge question (rules §6).
