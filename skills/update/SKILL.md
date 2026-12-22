---
name: update
description: Updates autopilot and brings the repository's profile up to date with the new version - new settings get their recommended defaults, and only settings that need a person's choice are asked. Use when the user says "update autopilot", after the plugin was updated, or when status shows the profile is older than the plugin.
---

# Update autopilot

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts`.

1. Tell the user the plugin itself updates with `/plugin update autopilot` (or
   `claude plugin update autopilot@autopilot-bright`) and that Claude Code then needs a
   restart. Skip this when they already did it.
2. Compare the profile with the current defaults:
   ```
   sh {scripts}/run scan.py > <scratch>/autopilot-scan.json
   sh {scripts}/run config.py defaults --scan <scratch>/autopilot-scan.json > <scratch>/autopilot-defaults.json
   sh {scripts}/run config.py show > <scratch>/autopilot-current.json
   ```
   Keys in the defaults that the profile lacks are new settings: add them with their default
   value. Ask (with `AskUserQuestion`, recommended first) only about a new setting whose default
   could surprise the user.
3. Also report what changed in the repository since init: a new base branch, a different commit
   format in recent history, new verify commands, new hooks. Offer to update those entries.
4. Save with `sh {scripts}/run config.py write --scope <the scope it came from>`, then run
   `sh {scripts}/run rehearse.py` and report the result.
