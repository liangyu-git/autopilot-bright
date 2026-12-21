---
name: update
description: Updates autopilot-bright and brings the repository's profile up to date with the new version - new settings get their recommended defaults, and only settings that need a person's choice are asked. Use when the user says "update autopilot", after the plugin was updated, or when status shows the profile is older than the plugin.
---

# Update autopilot-bright

`{scripts}` is the `scripts` folder two levels above this skill's folder.

1. Tell the user the plugin itself updates with `/plugin update autopilot-bright` (or
   `claude plugin update autopilot-bright@autopilot-bright`) and that Claude Code then needs a
   restart. Skip this when they already did it.
2. Compare the profile with the current defaults:
   ```
   python3 {scripts}/scan.py > <scratch>/autopilot-scan.json
   python3 {scripts}/config.py defaults --scan <scratch>/autopilot-scan.json > <scratch>/autopilot-defaults.json
   python3 {scripts}/config.py show > <scratch>/autopilot-current.json
   ```
   Keys in the defaults that the profile lacks are new settings: add them with their default
   value. Ask (with `AskUserQuestion`, recommended first) only about a new setting whose default
   could surprise the user.
3. Also report what changed in the repository since init: a new base branch, a different commit
   format in recent history, new verify commands, new hooks. Offer to update those entries.
4. Save with `python3 {scripts}/config.py write --scope <the scope it came from>`, then run
   `python3 {scripts}/rehearse.py` and report the result.
