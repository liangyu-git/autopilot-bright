---
name: merge
description: Merges pull requests that autopilot opened, solves a conflict between them, deletes their branches and brings the user's folder up to date. Use it FIRST, before any git or gh command, whenever the user asks to merge a pull request ("merge #12", "merge 1 and 2 into main", "yes, merge it") in a repository where autopilot is set up or pull request titles end with "(autopilot)", also in a conversation that did not make them.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh pr view *), Bash(gh pr list *), Bash(git fetch *)
---

# Merge what autopilot made

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`. The user's words are the yes: to the
merge, to deleting the branch, and to bringing their folder up to date, unless they say `only merge`.

1. With the Read tool: `{refs}/rules.md` (§6 "Merging" is what you do here) and `{refs}/unattended.md`: one plain command at a time, no
   loops, no variables, no `git -C`. Only the merges themselves are meant to ask for a click.
2. `sh {scripts}/run config.py show`: the merge method, the commit format, the branch names. No profile: say that autopilot is not set
   up here, and merge as the user asked, without the rest.
3. For each pull request, `gh pr view <n> --json number,title,state,isDraft,headRefName,headRefOid,baseRefName,mergeable,statusCheckRollup,reviewDecision`.
   Its branch is not one of the profile's: it is not autopilot's work; merge it when they named it, and leave its branch alone. CI still
   runs: wait with `sh {scripts}/run checks.py <n> --head <headRefOid>` in the background (rules §5 says what its exit codes mean), then merge.
   CI failed, or the project's rules want a review it does not have: say so and ask before you merge that one. A draft that
   is verified: `gh pr ready <n>` first.
4. Merge them one after the other as rules §6 says, "Several" too: the commit message, the conflict with the one before.
5. `sh {scripts}/run task.py tidy <slug> ...` with the slugs of those that were merged: what stands in the branch's name where the profile's
   `branch_template` has `{slug}` (a fix: `fix-<id>`). When it prints a `cd`, that is the next command, on its own.
6. Answer in the user's language, in a few lines: what is merged, what it printed about branches and their folder, a conflict you solved and
   how, and which other open pull requests of autopilot conflict now, with the line that brings them up to date.
