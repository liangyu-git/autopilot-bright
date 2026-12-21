---
name: status
description: Shows where autopilot-bright stands in the current repository - plugin version, profile, team, task worktrees with each run's stage, and open autopilot pull requests. Use when the user asks for autopilot status, what autopilot is doing, which runs are open, or how far a run got.
---

# Autopilot status

`{scripts}` is the `scripts` folder two levels above this skill's folder.

1. Run `python3 {scripts}/status.py`.
2. For a run the user asks about, run `cd <its worktree> && python3 {scripts}/tickets.py show`
   and summarise its stage, stories by status, decisions waiting for review, and the PR.
3. Answer in the user's language, briefly. When there is no profile, say to run
   `/autopilot-bright:init`. When a task worktree has uncommitted changes and no run is active,
   say so: it may be a run that stopped.
