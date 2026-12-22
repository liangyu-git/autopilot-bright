---
id: E01-S02
title: Text, checks and subagents
status: done
epic: E01
depends: E01-S01
---

# E01-S02 Text, checks and subagents

## Story

Nothing the shell, GitHub or a background subagent does can garble or stall a run.

## Acceptance criteria

- [x] R-6
- [x] R-7, with a fake gh on PATH for: no checks yet, pending, passed, failed, old head, none, timeout
- [x] R-8
- [x] The skills, rules, unattended.md and rehearse.py use the new forms

## Follows

scripts/tickets.py `main`; scripts/rehearse.py `forms`; references/*.md; skills/{quick,full,fix}/SKILL.md; design.md.

## Plan

1. `tickets.py ... --stdin`: `key: value` texts from a quoted heredoc; titles, table cells and notes fold to one line.
2. `scripts/checks.py <pr>`: first check, the checked out commit only, a late second workflow, repeated attempts, five ways to end.
3. rules.md says once how text is passed, how CI is awaited and how a subagent is awaited; the skills point there.

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.

Result: `tests/test_text.py` (5) and `tests/test_checks.py` (9) failed first, then passed, on Python 3.12 and 3.8; all 23 classes pass;
the plugin validates; the rehearsal of this repository passes. `checks.py` read the two real checks of pull request #2.
Not tried live: a permission prompt for a heredoc after `sh <scripts>/run`, and a run without a terminal.

- 2026-12-22T13:42 done: reviewed, 18 findings of the two stories fixed; 33 test classes pass
