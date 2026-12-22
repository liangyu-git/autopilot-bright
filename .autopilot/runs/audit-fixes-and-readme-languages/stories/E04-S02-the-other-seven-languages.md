---
id: E04-S02
title: The other seven languages
status: done
epic: E04
depends: E04-S01
---

# E04-S02 The other seven languages

## Story

The same page and demo in each language.

## Acceptance criteria

- [ ] R-21
- [ ] R-21b: one reviewer per language group, not the writer
- [ ] R-22
- [ ] R-23 for every language

## Follows

README.md and docs/demo from E04-S01.

## Plan

One page per language in docs/, the same shape as README.md (tests/test_readme.py), one demo each. Two reviewers who wrote none of it read the pages against the English: zh-Hant, zh-Hans, ja, ko; and es, fr, de. About 130 corrections, nearly all taken; the bell now says "to confirm" everywhere, because the team has already decided.

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed. `node docs/demo/make.mjs --check`.

- 2026-12-22T14:37 done: reviewed by the second audit, findings fixed
