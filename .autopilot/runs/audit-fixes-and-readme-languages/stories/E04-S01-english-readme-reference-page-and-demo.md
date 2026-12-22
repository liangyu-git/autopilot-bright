---
id: E04-S01
title: English README, reference page and demo
status: ready
epic: E04
depends: E03-S02
---

# E04-S01 English README, reference page and demo

## Story

The English page, the details behind it, and a demo drawn by the real strip.

## Acceptance criteria

- [ ] R-21 for English
- [ ] R-23 for English, looked at in light, dark, phone width and reduced motion
- [ ] R-24 with the mapping table

## Follows

README.md; hooks/flight/strip.ts; ux.md; design.md "README and demos".

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed. `node docs/demo/make.mjs --check`.
