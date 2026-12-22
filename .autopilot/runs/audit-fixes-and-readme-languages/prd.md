---
status: ready
owner: pm
---

# Finish the 0.3.0 audit, audit again, and a README people can use in their language

## Problem
An audit of 0.3.0 listed 26 problems; 0.3.1 closed four (2, 3, 11, 18). The other 22 still break or
confuse real runs: this very run hit item 1 within a minute (`name the run with --run (found 2)`).
The strip speaks five languages nobody has reviewed (ja, ko, es, fr, de), and the README is one long English page with
no picture of what the product does.

## Users and situations
- Someone who started a run and walked away: anything that stops or misleads it costs the whole absence.
- Someone who comes back in a new session (`claude --continue`) and expects the run to go on.
- Someone setting autopilot up in a repository that is not Python or Node.
- Someone who meets the project on GitHub and does not read English.

## Goals
- G-1: every open audit item is reproduced, fixed and held by a test, or shown not to be a problem.
- G-2: a second, independent audit covers the whole plugin; what it finds is fixed, or listed with the reason.
- G-3: a reader in any offered language can install, start and stop a run from the README alone.
- G-4: the strip only speaks languages that were reviewed.

## Scope
- In: audit items 1, 4-10, 12-17, 19-26; the strip's languages; README, demos, reference page; CI for them.
- Out: a release (version bump, tag): the repository does that in its own pull request. Merging.
  Strip languages other than Chinese and English: they wait for a native reader.

## Requirements
Runs hold together
- R-1 (1): without `--run`, `tickets.py` works on the run of the current branch, however many merged runs
  the checkout holds; `status.py` shows a task's own run, not the merged ones.
- R-2 (4, 19): a run taken up in another session belongs to that session from its first command that works on it
  (`task.py start`, `tickets.py stage`, `decide`, `add`, `mark`; looking with `show` or `status` takes nothing over); the strip
  moves with it, and SessionStart says where the run was after `--continue`/`--resume` too.
- R-3 (7): a bug id with capitals or other characters gives a valid slug, the same one in
  `task.py`, `tickets.py` and the route; the branch keeps the id as written, except characters git refuses, which become `-`.
- R-4 (8): `task.py start` on a branch whose pull request was merged (merge, squash or rebase) does
  not resume it, nor start a slug whose run is already in the base: it says so and gives a start command
  (slug, and id for a fix) that is free. When nothing can tell whether it was merged, it resumes as today.
- R-5 (10): `task.py finish` never removes the folder the shell stands in; it says which `cd` to type, and the skills and rules leave the folder first.
- R-6 (5): requests, decisions, notes and titles reach the scripts unchanged when they contain
  backticks, `$` or quotes; a request keeps its newlines, one-line records (table cells, titles) fold them; the skills use that form.
- R-7 (6): one command waits for a pull request's checks: it waits for the first check to appear, follows
  the final head only, tells passed, failed, none and timed out apart, and the skills run it in the background.
- R-8 (9): the skills and rules say how to wait for a subagent that Claude Code runs in the background.

Reads the repository right
- R-9 (12): only a rule that keeps tools off the host drops the host's checks; the word "container" alone does not.
- R-10 (13): the same test suite written two ways is one check.
- R-11 (14): pytest without a pyproject, Gradle, Maven, .NET, Ruby and PHP projects get their test command.
- R-12 (15): a repository with no check is said to have none, by init, doctor and the start of a run.
- R-13 (16): a history without any AI trailer recommends none.
- R-14 (17): the rehearsal runs the hooks of the settings files as Claude Code would: regex matchers count, a hook's `if` is honoured.

Says it right
- R-15 (strip): the strip and the announcement speak English and Traditional and Simplified Chinese, each
  phrase reviewed in this run; any other request language gets English. init no longer translates phrases on its own.
- R-16 (22): the profile's own phrases apply only to flights in the profile's `flight.language` (none set: English); phrases saved earlier for another language keep working there.
- R-17 (20): the start check's notices, and the line the hook puts before them, are in the user's language (`task.py start --language`): English, Traditional or Simplified Chinese.
- R-18 (21): every default profile key is read by a script or named in a skill or rule that acts on it; saved profiles with a removed key stay valid.
- R-18b: updating the plugin alone never reports that the repository changed.
- R-19 (23, 24, 26): the broken sentence, the manifest's promise and the update steps are right.
- R-20 (25): CI validates the plugin and runs the strip's tests.
- R-26 (added by the user during the run): no document, page, demo or message names the roles by a person's name.
  The default name of a role is its job: Captain, PM, Advisor, PO, UX Designer, Architect, Developer, Reviewer, QA. A
  user who wants names sets them at init, and then they are shown. The captain's announcement without a name of its own says
  "Captain", not "Captain Captain". Profiles that hold the old default names get the jobs through /autopilot:update.

README
- R-21: README in English, 繁體中文, 简体中文, 日本語, 한국어, Español, Français and Deutsch, linked to
  each other: what it is, demo, install, first flight, the three commands with examples, the strip,
  coming back, stopping, when something is wrong, update and remove, where details are.
- R-21b: every translation is reviewed by someone other than its writer, against the English text, for meaning and natural wording; the pages without a native review say so in one line and welcome corrections.
- R-22: a test compares every README with the English one: headings, commands, links, demo.
- R-23: one animated SVG per language, its strip drawn by the real `strip.ts` in the language the product
  would use there; readable in light and dark, still for reduced motion; a check fails when a demo is out of date.
- R-24: reference details live in `docs/`, every section of today's README is found in the new one or in docs/ (a table in the story file maps them).

Second audit
- R-25: a reviewer who did not write the fixes reads every file and reproduces what they find; each real
  finding is fixed with a test, or listed under Not done with the reason.

## Success criteria
- Every fixed behaviour has a test that failed before the fix; wording-only items (R-8, R-19) are checked by the review.
- Python tests (3.8 and 3.13), `claude plugin validate` and `claude plugin test` pass in CI on the final head.

## Existing product this touches
`scripts/` (tickets, task, hooks, scan, config, doctor, rehearse, status), `hooks/flight`, all skills
and `references/`, `tests/test_scripts.py`, `.github/workflows/test.yml`, `README.md`.

## Open questions
- Q-1: which README languages. The request says "several" -> the eight the strip had.
- Q-2: who gives the strip's other languages their native review -> nobody yet; they are taken out.

## Advisor critique
- Fix branches, merged state, unknown state (R-3, R-4): accepted; R-3 and R-4 now cover ids, merged run folders and "cannot tell". Two ids that differ only in case or punctuation: declined, no tracker makes them.
- One pull request is big: declined. The request names all of it for one run; each story is its own commits, so it can be reviewed in parts. G-2 now agrees with R-25.
- Strip languages: accepted. The count is five; Simplified Chinese is part of "Chinese" and is reviewed here; saved phrases and "no language" are defined. A request in kanji only is taken for Chinese in the announcement alone; the strip itself uses the language Claude names.
- README languages without a native review: accepted; R-21b, and a decision marked for review.
- Who takes a run over (R-2): accepted. A plain new session is told nothing: declined to add it, `status` and `task.py list` show open runs.
- Finish (R-5), text (R-6), snapshot after an update (R-18b), language of notices (R-17), definitions (R-18, success criteria): accepted.
- Hooks of other plugins in the rehearsal: declined here; R-14 says settings files.
- Tooling for demos and CI: accepted; design.md names it, the CI story proves it runs without a sign-in.
