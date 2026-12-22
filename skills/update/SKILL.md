---
name: update
description: Updates autopilot and brings the repository's profile up to date with the new version - new settings get their recommended defaults, and only settings that need a person's choice are asked. Use when the user says "update autopilot", after the plugin was updated, or when status shows the profile is older than the plugin.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Update autopilot

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts`.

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
   Keys in the defaults that the profile lacks are new settings: add them with their default
   value. Ask (with `AskUserQuestion`, recommended first) only about a new setting whose default
   could surprise the user. Roles that still have the names earlier versions gave them are called by
   their job after step 4, which does that by itself; a name the user chose stays. Say so in one line.
3. Also report what changed in the repository since init: a new base branch, a different commit
   format in recent history, new verify commands, new hooks. Offer to update those entries.
4. Save with `sh {scripts}/run config.py write --from profile --scope <the scope it came from>` and
   one `--set key=<JSON>` per change (`--from defaults` when the user wants to start over), then
   `sh {scripts}/run config.py permissions --apply` when `.claude/settings.local.json` holds
   autopilot's rules, so that they match this version. Run `sh {scripts}/run rehearse.py` and
   report the result, then `sh {scripts}/run doctor.py --remember`.
