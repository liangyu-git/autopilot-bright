---
id: E01-S02
title: Text, checks and subagents
status: ready
epic: E01
depends: E01-S01
---

# E01-S02 Text, checks and subagents

## Story

Nothing the shell, GitHub or a background subagent does can garble or stall a run.

## Acceptance criteria

- [ ] R-6
- [ ] R-7, with a fake gh on PATH for: no checks yet, pending, passed, failed, old head, none, timeout
- [ ] R-8
- [ ] The skills, rules, unattended.md and rehearse.py use the new forms

## Follows

scripts/tickets.py `main`; scripts/rehearse.py `forms`; references/*.md; skills/{quick,full,fix}/SKILL.md; design.md.

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.
