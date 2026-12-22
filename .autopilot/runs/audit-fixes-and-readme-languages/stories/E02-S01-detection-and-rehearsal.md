---
id: E02-S01
title: Detection and rehearsal
status: in-progress
epic: E02
depends: E01-S02
---

# E02-S01 Detection and rehearsal

## Story

Whatever the project is written in, init finds its checks and doctor says when there are none.

## Acceptance criteria

- [ ] R-9
- [ ] R-10
- [ ] R-11
- [ ] R-12
- [ ] R-13
- [ ] R-14
- [ ] R-18b: each with a test that failed first

## Follows

scripts/scan.py `commands`; scripts/config.py `defaults`; scripts/doctor.py `snapshot`, `preflight`, `profile_checks`; scripts/rehearse.py `bash_hooks`; design.md.

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.
