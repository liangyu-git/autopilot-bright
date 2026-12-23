---
name: update
description: Updates autopilot and brings the repository's profile up to date with the new version - new settings get their recommended defaults, and only settings that need a person's choice are asked. Use when the user says "update autopilot", after the plugin was updated, or when status shows the profile is older than the plugin.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Update autopilot

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts`.

Speak the language the user writes in. A command alone does not tell: then the one
`sh {scripts}/run config.py get language` prints. When it is null nobody was asked yet: ask first of all, as init's
step 0 does, and save the answer in step 4 with `--set 'language="<code>"'`; it stays on this machine.

1. Tell the user how the plugin itself updates: in a terminal, these two lines (the first fetches the
   list of versions, without it the second may find nothing new), then start Claude Code again and
   give `/autopilot:update` there. Skip this when they already did it.
   ```
   claude plugin marketplace update autopilot-bright
   claude plugin update autopilot@autopilot-bright
   ```
2. Compare the profile with the current defaults:
   ```
   sh {scripts}/run scan.py --save
   sh {scripts}/run config.py defaults
   sh {scripts}/run config.py show
   ```
   Keys in the defaults that the profile lacks are new settings: step 4 adds them by itself with
   their recommended value and prints their names. Ask (with `AskUserQuestion`, recommended first) only
   about a new setting whose default could surprise the user. Roles that still have the names earlier
   versions gave them are called by their job now, and step 4 takes the old names out of the file; a name
   the user chose stays. Say so in one line. Records of runs: a profile from 0.7.0 or before may have `commit_artifacts` `true` without anybody
   having chosen it; new projects have `false` (they stay on this computer, and no files of autopilot end up in the project). Ask which they want. In a profile of version 2 or before, `paid_calls` and `deploy` said `never` without
   anybody having been asked: they are `ask` now, so a run that needs one asks at its start. Say that in one line too, and that
   `allowed` or `never` can be set.
3. Also report what changed in the repository since init: a new base branch, a different commit
   format in recent history, new verify commands, new hooks. Offer to update those entries.
4. Save with `sh {scripts}/run config.py write --from profile --scope <scope>` and
   one `--set key=<JSON>` per change (`--from defaults` when the user wants to start over). The scope is
   the one `_scopes` in `show` names. With both, `shared` first: the new settings and what holds for the
   whole team, and tell the user to commit `.autopilot/profile.json`. Then `local`, only for what this person wants
   otherwise on this machine: it keeps their name and what differs, and it wins. Then
   `sh {scripts}/run config.py permissions --apply` when `.claude/settings.local.json` holds
   autopilot's rules, so that they match this version. Run `sh {scripts}/run rehearse.py` and
   report the result, then `sh {scripts}/run doctor.py --remember`.
