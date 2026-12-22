---
name: init
description: Sets autopilot up in the current repository. Scans how the repository works (commit format, branch names, base branch, merge method, CI, test commands, rules files, Claude hooks), asks the user only what it cannot tell, with a recommended default for everything, names the team, saves the profile, adds the permissions unattended runs need, and rehearses every command a run will use against the repository's hooks. Use when the user says "set up autopilot", "init autopilot", "configure autopilot", or before the first run in a repository; also to change the answers later.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Set up autopilot in this repository

The goal: after this, the user can start `/autopilot:quick`, `:full` or `:fix` and walk
away. Ask as little as possible: every question has a recommended answer first, and a user who
accepts every recommendation answers one screen.

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`. Speak the user's language.
## 1. Scan

Write each command on its own, with the paths written out: no variables, no `;` chains. That is
what lets them run without a prompt. First the tools:

- `sh {scripts}/run --which` finds [uv](https://docs.astral.sh/uv), which runs the plugin's
  scripts and brings a Python when the machine has none. Nothing found: ask once, "autopilot runs
  its scripts with uv. Install it?" Options: install it (Recommended): `sh {scripts}/run --setup`
  runs uv's official installer for this user, no root / I install it myself: say how
  (`brew install uv`, `winget install astral-sh.uv`, or the site) and stop here.
- `gh auth status`: not signed in, carry on, but say in the report that no run can open a pull
  request until `gh auth login` is done.

```
sh {scripts}/run scan.py --save
sh {scripts}/run config.py defaults
```

The first prints and keeps the scan, the second prints the profile recommended from it. When
`sh {scripts}/run config.py show` already prints a profile, this is a re-run: start from that
profile instead, and ask only what the user wants to change.

Read every file in the scan's `rules_files` yourself. They may state rules the scan cannot
parse: a branch pattern in prose, "PRs in English", where tests must run (a container, a server
over SSH), files that must never be committed, a CI command. Fold what they say into the draft
(for example a `verify` entry `{"name": "api tests", "cwd": ".", "run": "docker compose run --rm api pytest"}`
or `ci.command`), and note each one as "from <file>".

## 2. Show what was found

One compact table, one row per item: what autopilot will do, where it came from, and a mark
for confidence (`✓` high, `?` medium or low). Items:

base branch · branch names · bug-fix branch names · commit format (style, sections, AI trailers)
· merge method and policy · PR (draft, language, title suffix, template) · verification
commands · CI (wait for checks, CI command) · task worktree folder, files copied in, setup
commands · docs to keep current · team · keep-going (the run continues until done, like `/goal`)
· token saver (compact at 50% of the auto-compact window).

## 3. Ask: one screen in the common case

One `AskUserQuestion` call with these four questions (recommended option first, marked
"(Recommended)"):

1. **Settings**: "Use everything above as shown?" Options: use as shown (Recommended) / review
   each group / review only the `?` items (only when there are some).
2. **Branch names**: the branch template for autopilot's branches. Options, in order:
   - the repository's detected pattern with `autopilot-` before the topic, e.g.
     `dev/{user}/autopilot-{slug}` (Recommended when a pattern was detected);
   - the detected pattern as is, e.g. `dev/{user}/{slug}`;
   - `dev/{user}/autopilot-{slug}` (Recommended when nothing was detected) or `autopilot/{slug}`;
   - `feature/{slug}`.
   "Other" takes a custom template with `{user}`, `{slug}`, `{type}` (feat/fix). The bug-fix
   template follows the same choice with `fix-{id}` for the topic.
3. **Team**: "Use the default team?" Options: use the defaults (Recommended) / rename some.
   Show the roster with `{refs}/team.md`'s roles.
4. **Unattended permissions**: "Let runs go without permission prompts?" Options:
   - add autopilot's rules to `.claude/settings.local.json` (Recommended): show
     `sh {scripts}/run config.py permissions` first; only reads, commits, pushes to the task
     branches, pull request commands, the plugin's scripts and the verify commands, plus the
     task worktree folder; nothing that merges or deletes; the file stays out of git. It also
     sets the token saver (`CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`) unless it was turned off;
   - I run Claude in auto mode or accept the prompts myself;
   - skip.

Then, only as chosen:
- **Review each group** / **the `?` items**: one `AskUserQuestion` per group (commits, merge and
  PR, verification and CI, worktrees and docs), up to four questions each, the current value as
  the recommended option. For verification, list the detected commands as options
  (multi-select) and let "Other" add one.
- **Rename some**: show the roster and ask the user to reply with the changes in chat, e.g.
  `captain=Ava, dev=Kim 🦊`. A name may be any text. An icon must pass the check
  `config.py write` makes (one emoji that terminals draw two columns wide); when one fails, say
  so and suggest a close one that passes. Offer `icons: ascii` (`[Name]` instead of icons) for
  terminals that draw no emoji.
- **Where to keep the answers** (ask only when the repository has other contributors and no
  shared profile yet): only me (Recommended): local, never committed / the whole team:
  `.autopilot/profile.json`, committed by the user.

## 4. Save

```
sh {scripts}/run config.py write --from defaults --set 'branch_template="feature/{slug}"' --set 'verify=[{"name": "tests", "cwd": ".", "run": "make test"}]'
```

One `--set key=<JSON>` for each value that differs from the defaults, none when nothing does. On a
re-run use `--from profile`. (`--scope shared` when chosen; then tell the user to commit `.autopilot/profile.json`.) A
refusal lists the problems: fix the draft and write again. When `commit_artifacts` is false,
add `/<output_dir>/runs/` to `.git/info/exclude`.

When the user writes in a language other than English, Chinese, Japanese, Korean, Spanish, French
or German: translate every phrase of `ENGLISH` in `${CLAUDE_PLUGIN_ROOT}/hooks/flight/words.ts`
(short; keep the `{blanks}`) and save them with `--set 'flight.language="<tag>"' --set
'flight.words={...}'`, so the flight strip speaks it.

When the permissions option was chosen: `sh {scripts}/run config.py permissions --apply`.

## 5. Make the environment ready

```
sh {scripts}/run rehearse.py
sh {scripts}/run doctor.py
```

init ends with a machine that can run, not with a list of errors. For every `STOP` in the
rehearsal: when the profile caused it (a commit format the hook wants differently, a base branch
the hook requires), fix the profile, save, rehearse again. When a repository hook asks on a form
that cannot be written more plainly, tell the user which step of a run will wait for a click and
why; never change the repository's hooks.

For what doctor finds, make one `AskUserQuestion` call (multi-select, every fix you can do
yourself marked as recommended), then do the chosen ones. With nobody to answer, change nothing on
the machine: list each finding with its fix in the report.

- **identity, email**: the address to commit with. Offer the ones this repository's history
  already uses for this person, and the GitHub noreply address of the account; set it with
  `git config user.email <address>` for this repository only. In a public repository an address
  stays in the history for good.
- **github**: `gh auth switch --user <account>` when doctor names an account that can write (say
  that this changes the active account for every repository on the machine). A sign-in needs the
  user: ask them to type `! gh auth login` here, and wait.
- **verify**: a tool that is missing: install it the way the project's README says, or change the
  check to one that runs here (a container, a server).
- **worktrees, origin, history, remote**: say what is wrong and offer the fix doctor names.

Run doctor again until only things the user chose to leave are left, then keep the state, so
that later runs can tell what changed:

```
sh {scripts}/run doctor.py --remember
```

## 6. Report

Short, in the user's language:
- what was set (the table, now final), where the profile lives;
- the rehearsal result: "runs go unattended" or which steps will stop;
- when permission rules were added: they apply from the next session, so start a new one (or
  `/clear`) before the first run;
- how to use it:
  - `/autopilot:quick <change>`: one change, one pull request;
  - `/autopilot:full <idea>`: PRD, epics, stories, every story built, one pull request;
  - `/autopilot:fix <issue links, a label, a bug-list PR or file>`: one pull request per bug;
  - `/autopilot:status`, `:doctor`, `:update`;
- while a run is open, a plane above their own status line shows where it is (it leaves by itself;
  `flight.enabled: false` turns it off, `flight.motion: false` stops the movement);
- on a laptop, keep it awake during long runs (macOS: `caffeinate -i`); for a run with no
  terminal at all: `claude -p "/autopilot:full <idea>" --permission-mode auto`.
