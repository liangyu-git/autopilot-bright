---
name: status
description: Shows where autopilot stands in the current repository - plugin version, profile, team, task worktrees with each run's stage, and open autopilot pull requests. Use when the user asks for autopilot status, what autopilot is doing, which runs are open, how far a run got, or which decisions of a run they can look at ("decisions", 「看決定」).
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
   say so: it may be a run that stopped. Decisions that the user may want to look at are told in words, with what to write to change them:
   `sh {scripts}/run tickets.py confirm --run <slug>` prints them. When they agree with some, record it with the same command and their
   numbers, or `all`; only what they agreed to in words.
   A run under "stopped, not finished" is not done, whatever its branch looks like: say what is built, what is missing, and never offer a
   pull request for it as it is.
   An open pull request is called ready to merge only together with what the project's rules want first (a person's review, say).
4. For a run that is not finished, stopped ones too, end with the word that goes on with it ("continue"), and ask nothing else about it: no decision put
   up again, no choice of how far to go. When they say so: read `${CLAUDE_PLUGIN_ROOT}/references/rules.md`, then
   `sh {scripts}/run task.py start <slug>`, and take the run to its end as the skill of its mode says.
