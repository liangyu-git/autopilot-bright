---
id: E01-S01
title: The right run, session, slug and folder
status: done
epic: E01
depends: 
---

# E01-S01 The right run, session, slug and folder

## Story

A run is found, taken up, started and finished without a person helping.

## Acceptance criteria

- [x] R-1
- [x] R-2
- [x] R-3
- [x] R-4
- [x] R-5: each as the PRD says, each with a test that failed first

## Follows

scripts/tickets.py `run_dir`, `update_marker`; scripts/task.py; scripts/hooks.py; scripts/flight.py; scripts/status.py; design.md "Runs hold together".

## Plan

Tests first in `tests/test_runs.py` (the shared throwaway repository moved to `tests/helpers.py`), each seen
failing, then one commit per item.

## Result

- R-1: `common.run_of_branch`, used by `tickets.py` and `status.py`. With no run made on the branch it refuses, also
  when the checkout holds a single run: that one is a merged run of another branch. `new` fills the branch in.
- R-2: `tickets.take_over` (start, stage, decide, add, mark) and `flight.adopt`; hook `where` on `compact|resume`.
- R-3: `common.slug`. R-4: `task.merged`, by GitHub, then by git; a merge commit, a rebase and a squash are told
  from a branch without a commit. R-5: `finish` refuses from inside; `start` prints `checkout`.
- Also fixed: `status` and `task.py list` found no task when the worktree folder is reached through a link;
  `finish` took a merged, deleted branch for unpushed work.

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.

- 21 test classes pass on Python 3.12 and 3.8; `claude plugin validate` and `claude plugin test` (19) pass.

## Review

All ten findings were real and are fixed, each with a test that failed first: names that lose letters get a hash and
a folder of another branch is refused; a pull request that went on elsewhere, a squash without GitHub, one with a solved conflict and a
merged branch that is gone count as merged; `finish` ends the run; ending or refusing a run leaves no wrong strip;
one run of several moves alone; a stopped rebase and a merged run on the same branch are told apart. Not told
without GitHub: a squash that solved a conflict and whose branch has code after its records; it resumes, no work is lost.

- 2026-12-22T13:42 done: reviewed, 18 findings of the two stories fixed; 33 test classes pass
