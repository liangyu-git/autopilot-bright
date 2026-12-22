---
name: status
description: Shows where autopilot stands in the current repository - plugin version, profile, team, task worktrees with each run's stage, and open autopilot pull requests. Use when the user asks for autopilot status, what autopilot is doing, which runs are open, or how far a run got.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Autopilot status

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts`.

1. Run `sh {scripts}/run status.py`.
2. For a run the user asks about, run `cd <its worktree>`, then `sh {scripts}/run tickets.py show`
   and summarise its stage, stories by status, decisions waiting for review, and the PR.
3. Answer briefly, in the language the user writes in; a command alone does not tell, so then in the one
   `sh {scripts}/run config.py get language` prints. When there is no profile, say to run
   `/autopilot:init`. When a task worktree has uncommitted changes and no run is active,
   say so: it may be a run that stopped.
