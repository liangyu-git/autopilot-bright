---
id: E04-S02
title: The other seven languages
status: ready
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

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed. `node docs/demo/make.mjs --check`.
