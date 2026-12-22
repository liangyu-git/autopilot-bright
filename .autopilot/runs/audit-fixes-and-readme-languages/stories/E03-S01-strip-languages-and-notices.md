---
id: E03-S01
title: Strip languages and notices
status: ready
epic: E03
depends: E02-S01
---

# E03-S01 Strip languages and notices

## Story

The strip and the notices speak Chinese and English well, and nothing else.

## Acceptance criteria

- [ ] R-15
- [ ] R-16
- [ ] R-17

## Follows

hooks/flight/words.ts, strip.ts, strip.test.tsx; scripts/flight.py; scripts/doctor.py `preflight`; scripts/hooks.py `told`; skills/init/SKILL.md step 4.

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.
