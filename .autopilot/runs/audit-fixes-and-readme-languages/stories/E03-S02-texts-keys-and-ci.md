---
id: E03-S02
title: Texts, keys and CI
status: ready
epic: E03
depends: E03-S01
---

# E03-S02 Texts, keys and CI

## Story

No text promises too much, no setting does nothing, and CI runs every check there is.

## Acceptance criteria

- [ ] R-18
- [ ] R-19
- [ ] R-20: both plugin commands run in CI without a sign-in

## Follows

scripts/config.py; skills/fix/SKILL.md; skills/update/SKILL.md; .claude-plugin/plugin.json; .github/workflows/test.yml.

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.
