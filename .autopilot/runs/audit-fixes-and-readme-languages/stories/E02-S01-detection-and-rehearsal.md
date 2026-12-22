---
id: E02-S01
title: Detection and rehearsal
status: done
epic: E02
depends: E01-S02
---

# E02-S01 Detection and rehearsal

## Story

Whatever the project is written in, init finds its checks and doctor says when there are none.

## Acceptance criteria

- [x] R-9
- [x] R-10
- [x] R-11
- [x] R-12
- [x] R-13
- [x] R-14
- [x] R-18b: each with a test that failed first

## Follows

scripts/scan.py `commands`; scripts/config.py `defaults`; scripts/doctor.py `snapshot`, `preflight`, `profile_checks`; scripts/rehearse.py `bash_hooks`; design.md.

## Plan

Rehearsal first (R-14), then what init remembered (R-18b), a project without a check (R-12), the host rule
(R-9), one suite once (R-10), the trailer (R-13), more toolchains (R-11). Each with its failing test.
Tests: `tests/test_rehearse.py`, `tests/test_environment.py`, `tests/test_detect.py`.

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.

Result: all test classes pass on Python 3.12 and 3.8. The host rule was also held against ten real rules
files on this machine: the five that say the host has no node are heard, the others are not. A project with
pytest in requirements.txt was run for real; Gradle, Maven, .NET, Ruby and PHP were not.

After the review: the scan hears only the plainest host rule and init checks the rest by eye; tests are suggested
only where there are some, every .NET test project once; CI's own steps are kept; the rehearsal follows
onFailure, timeouts and commands behind a wrapper. A venv for projects with only a requirements list was left out:
it needs a folder git does not ignore everywhere, so doctor names the missing tool instead.

- 2026-12-22T13:54 done: ten review findings handled
