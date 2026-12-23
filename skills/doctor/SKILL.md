---
name: doctor
description: Checks that autopilot can run unattended in the current repository - Python and git, the profile, the remote, gh sign-in, the worktree folder, verify tools, and a rehearsal of every command a run uses against the repository's hooks - and explains how to fix each problem. Use when the user asks to check autopilot, when a run stopped for a permission prompt, or after changing the repository's hooks or CI.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Autopilot doctor

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts`.

1. Run `sh {scripts}/run doctor.py`. Explain each finding in plain words with its fix; offer to do
   the fixes as init's step 5 does, then run it with `--remember`.
2. When `unattended` is not ok, run `sh {scripts}/run rehearse.py` and explain each `STOP`:
   which step of a run it would pause, which hook, and the fix (a profile change, a plainer
   command form, an allow rule via `sh {scripts}/run config.py permissions --apply`, or "this
   step needs a person by the repository's design"). It rehearses the kinds of command autopilot uses, not every command a
   project may need: say that. The user comes because a run stopped: `doctor.py` prints the whole command of every click of the
   last runs, and `sh {scripts}/run config.py permissions` the rules (read no settings files with commands of your own: that would ask for
   a click too). Name what would let it through: a plainer form, a `verify` or `serve` entry, or a rule of
   their own.
   A check that fails here because the test or the script it calls came with a pull request that is not merged yet is no fault: say that it
   works once that one is merged.
3. Offer to make the fixes that change only autopilot's own files (the profile, the local
   permission rules). Never change the repository's hooks or shared settings.
4. No plane above the status line although a run is open: Claude Code was started before autopilot or before the project was a git
   repository, or is older than 2.1.354. The way back: quit, `claude update`, `claude --continue` in the project's folder.
5. Report in the language the user writes in (a command alone does not tell: then the one
   `sh {scripts}/run config.py get language` prints): what is fine, what is not, and the fix for each.
