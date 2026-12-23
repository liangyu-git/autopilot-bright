---
name: quick
description: Takes one change - a screen tweak, a new field, a small feature, a bug the user describes - from the request to a reviewed, verified draft pull request with nobody at the computer - its own worktree, plan, code, tests, independent review, screenshots, docs, CI - then stops for the user's merge decision. Use when the user hands over a change that fits one pull request and says "autopilot", "quick", "do it end to end", "just get it done", or leaves the edits to you. For work that needs a PRD, several screens or several stories, use full; for a list of bugs, use fix.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Quick: one change, one pull request

The user gave the request once. The next thing they see is a pull request that passed
verification, with the decisions the team made. Then you stop.

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`.
With the Read tool, each path written out (a shell variable would wait for a click), read `{refs}/rules.md` first, check that this is the right place (its first section), and follow it the whole way; read
`{refs}/team.md` and `{refs}/unattended.md`. The team speaks as itself:
the captain runs the stages, the dev builds, the reviewer reviews, and the PM, UX designer or
architect decide when a question of theirs comes up.

## 1. Start

- The slug, as the rules say ("Names used below"): `sh {scripts}/run task.py list` first.
- `sh {scripts}/run task.py start <slug> --language <the language the user writes in, e.g. en, zh-Hant, ja>`, then
  `cd <path>` as a command of its own. Work only there from now on.
- When its answer names a `run`: go on with that one (rules, "The run"). At stage `change`:
  `sh {scripts}/run task.py rebase`, plan what is asked now or still open (step 3), then steps 4 to 10 on
  the same pull request.
- Otherwise
  `sh {scripts}/run tickets.py new --slug <slug> --mode quick --language <the language the user writes in, e.g. en, zh-Hant, ja>
  --branch <branch> --base <base> --stdin (request: the request, verbatim)`

## 2. Understand

- Read the profile's `rules_files`. Find the code involved (CodeGraph's `codegraph_explore`
  when the repository has `.codegraph/`, else search), and the **closest existing
  implementation** of the same kind of thing: that is the pattern to follow.
- When the request turns out to need a PRD-sized decision (a new area, several screens, a data
  model), build what is safely in scope, list the rest under **Not done**, and say in the report
  that `full` fits it.
- Ask now for what only the user can allow (rules §6): they are still there. Nothing of that kind: no question.

## 3. Plan

Write the plan into the run folder as `plan.md`: files to change, the pattern followed (by
path), tests that will prove it, docs to update, screenshots to take. Log each non-obvious
choice with `tickets.py decide`.

## 4. Build

`sh {scripts}/run tickets.py stage build --next "Build plan.md, then verify with every verify entry"`

- Make the change; delete what it replaces. Comments say only why.
- Add or update tests the way the neighbouring code is tested. No test in the project yet: add the first (rules §5).
- Update docs (rules §4). Commit as you go, one thing per commit, in the profile's format.

## 5. Verify

`sh {scripts}/run tickets.py stage verify --next "Verify, then review"`

Run every `verify` entry of the profile (rules §5). Fix failures caused by the branch and run
again; note pre-existing ones.

## 6. Review

`sh {scripts}/run tickets.py stage review --next "Fix what the review found, verify again"`

Follow `{refs}/review.md`. Fix what is real, verify again.

## 7. Screenshots

When anything visible changed: `sh {scripts}/run look.py find`. "none", and no browser tool either: no pictures, say why in the
pull request, and go on. Else start the project with the `run` of the profile's `serve`, exactly as it stands there and in the
background (no `serve`: the repository's own way; a plain HTML file needs no server), wait with
`sh {scripts}/run look.py up <url>`, and capture the changed screens at a desktop and a narrow width:

```
sh {scripts}/run look.py shot <url or file> <run folder>/pictures/<name>.png --width 390 --script <run folder>/tmp/<name>.js
```

The JavaScript, written with the file tool, brings the page to the state to show (`document.querySelector('#search').value = 'zzz'`, then
its `input` event); not needed, no `--script`. Look at every picture yourself (a picture that does
not show the change means the work is not done), and stop the server.

Then `sh {scripts}/run task.py pictures <file> <file>` uploads them beside the branches, where they change neither the pull request's
commits nor the base branch, and prints the Markdown for the pull request's Screenshots section. Never one that shows a secret or a real
person's data. A picture that belongs into the project's documentation is committed there as well. It refuses: they stay on this
machine, and `task.py finish` prints where.
The report says where they can be seen: in the pull request, or each with its whole path in a line of its own. Say what could not be
captured and why.

## 8. Pull request

- On a pull request that is open already: `tickets.py stage pr --pr <number> ...` here, and update its text
  (`gh pr edit <n> --body-file <file>`, and `--title` when it no longer says what the change does) instead of opening one.
- `sh {scripts}/run tickets.py stage pr --next "Open the pull request, then CI on the final head"`
- Commit the run folder (`<output_dir>/runs/<slug>/`) in its own commit when
  `commit_artifacts` is true. This is the last commit (rules §2).
- `git push -q -u origin HEAD:<branch>`
- Write the body from `{refs}/templates/pr-body.md` (quick: no Plan, no Bug sections) to a file
  in the run folder's `tmp/` with the file tool, then
  `gh pr create --draft --base <base> --head <branch> --title '<title><pr.title_suffix>' --body-file <file>`
- `sh {scripts}/run tickets.py stage pr --pr <number> --next "Run CI on the final head of #<number>"`
  (local, not committed)

## 9. CI on the final head

Only after every commit is in. Run `ci.command` when set; when `ci.wait_for_checks`, wait with
`sh {scripts}/run checks.py <n>` in the background; the table in rules §5 says what to do for each way
it ends. However it ends, write the result into the pull request's Verification section
(`gh pr edit <n> --body-file <file>`). Green, or no CI to wait for: `gh pr ready <n>`, `tickets.py stage done`. Commit nothing after a
green CI: the version a person merges must be the version that was tested.

## 10. Finish and report

- `sh {scripts}/run task.py finish <slug>`, then `cd <checkout>` as a command of its own (rules §7)
- Report as rules §8 says: the PR link, what changed, screenshots, the decisions (those
  marked for review first), verification and CI, anything not done; the merge question last (rules §6).
