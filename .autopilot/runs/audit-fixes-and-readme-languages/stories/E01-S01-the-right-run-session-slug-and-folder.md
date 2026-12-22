---
id: E01-S01
title: The right run, session, slug and folder
status: ready
epic: E01
depends: 
---

# E01-S01 The right run, session, slug and folder

## Story

A run is found, taken up, started and finished without a person helping.

## Acceptance criteria

- [ ] R-1
- [ ] R-2
- [ ] R-3
- [ ] R-4
- [ ] R-5: each as the PRD says, each with a test that failed first

## Follows

scripts/tickets.py `run_dir`, `update_marker`; scripts/task.py; scripts/hooks.py; scripts/flight.py; scripts/status.py; design.md "Runs hold together".

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.
