---
id: E05-S01
title: Read everything again and fix what is real
status: done
epic: E05
depends: E04-S02
---

# E05-S01 Read everything again and fix what is real

## Story

A reader who wrote none of it reads every file and reproduces what they find.

## Acceptance criteria

- [ ] R-25

## Follows

The whole repository.

## Plan

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.

- 2026-12-22T14:37 done: 39 findings of three auditors: all fixed or answered
