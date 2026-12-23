---
name: init
description: Sets autopilot up in the current repository. Scans how the repository works (commit format, branch names, base branch, merge method, CI, test commands, rules files, Claude hooks), asks the user only what it cannot tell, with a recommended default for everything, names the team, saves the profile, adds the permissions unattended runs need, and rehearses every command a run will use against the repository's hooks. Use when the user says "set up autopilot", "init autopilot", "configure autopilot", or before the first run in a repository; also to change the answers later.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Set up autopilot in this repository

The goal: after this, the user can start `/autopilot:quick`, `:full` or `:fix` and walk
away. Ask as little as possible: after the language, every question has a recommended answer first,
and a user who accepts every recommendation answers one screen.

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`.

## 0. The language, before anything else

`/autopilot:init` alone does not tell which language the user speaks. Write nothing to them until you
know. The first of these that tells:

1. words of their own: with the command, or earlier in this conversation;
2. `language` in what `sh {scripts}/run -q config.py show` prints (nothing, "no profile" or null: not known);
3. the language they set for Claude Code, when your instructions name one.

None does: ask, with one `AskUserQuestion` and nothing before it. The question is
"Which language do you want to use? 要使用哪一種語言？", with the options `English`, `繁體中文`, `简体中文` and
`日本語`, each described in its own language and none recommended. "Other" takes any language: say so
in the question's text (`한국어, Español, Français, Deutsch ...`). With nobody to answer: English.

Everything from here on is in that language: the welcome, every question with its options, the table,
the report and the guide at the end. Step 4 saves it. When the user writes in another one later, follow them.

## 1. Welcome and scan

The user may never have used this. Before the first command of the scan, one short message:

- **where**: the project's name and folder, "I will set autopilot up here". This session's folder is
  not a git repository, is the home folder, or the user talks about another project: stop, and give
  the lines to type (`cd <the project's folder>`, `claude`, `/autopilot:init`);
- **what happens**: reading how the project works (nothing is changed), one screen of questions
  where every recommended answer is fine, a check of this machine, then the first flight;
- **what stays theirs**: nothing is merged or deployed and no money is spent without their yes, and their own files stay as they are.

On a re-run (a profile exists) skip the welcome.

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

Check one of them by eye every time: **are tools kept off this machine** (they run only in a container
or on a server)? The scan's `rule_hints.never_on_host` is true only for the plainest wording. Missed:
take the commands that would run here out of `verify` and `worktree_setup`, and use the ones the rules
name. Heard where there is no such rule: put them back.

## 2. Show what was found

One compact table, one row per item: what autopilot will do, where it came from, and a mark
for confidence (`✓` high, `?` medium or low). Items:

base branch · branch names · bug-fix branch names · commit format (style, sections, AI trailers)
· merge method and policy · paid calls and deploys (`ask`: a run asks at its start when it needs one; `allowed`; `never`) · PR (draft, language, title suffix, template) · verification
commands · CI (wait for checks, CI command) · task worktree folder, files copied in, setup
commands · docs to keep current · run records (in the pull request, or only on this machine: the default for a
public repository, because PRDs and decisions would be readable by everyone, and where GitHub did not say who
can read it; name which of the two it is) · team · keep-going (the run continues until done, like `/goal`)
· token saver (compact at 50% of the auto-compact window).

No verification command found: say it in plain words above the table ("I found no way to test this
project, so nothing would prove that a change works").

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
3. **Team**: "The roles are shown by their job (🧭 PM, 📐 Architect, 💻 Developer ...). Give some of them
   names?" Options: keep the jobs (Recommended) / give names. Show the roles of `{refs}/team.md`.
4. **Unattended permissions**: "Let runs go without permission prompts?" Options:
   - add autopilot's rules to `.claude/settings.local.json` (Recommended): show
     `sh {scripts}/run config.py permissions` first; only reads, commits, pushes to the task
     branches, pull request commands, the plugin's scripts and the verify commands, plus the
     task worktree folder; nothing that merges or throws work away; the file stays out of git. It also
     sets the token saver (`CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`) unless it was turned off;
   - I run Claude in auto mode or accept the prompts myself;
   - skip.

Then, when no verification command was found, always one more question: "How is this project tested?"
Options: a command its README or CI hints at / go on without one, and the first flight adds a first
test (Recommended when there is no hint). "Other" takes the command.

Then, only as chosen:
- **Review each group** / **the `?` items**: one `AskUserQuestion` per group (commits, merge and
  PR, verification and CI, worktrees and docs), up to four questions each, the current value as
  the recommended option. For verification, list the detected commands as options
  (multi-select) and let "Other" add one.
- **Give names**: show the roles and ask the user to reply with the changes in chat, e.g.
  `captain=Ava, dev=Kim 🦊`, saved as `--set 'team.captain.name="Ava"'`. A name may be any text. An icon must pass the check
  `config.py write` makes (one emoji that terminals draw two columns wide); when one fails, say
  so and suggest a close one that passes. Offer `icons: ascii` (`[Name]` instead of icons) for
  terminals that draw no emoji.
- **Where to keep the answers** (ask only when the repository has other contributors and no
  shared profile yet): only me (Recommended): local, never committed / the whole team:
  `.autopilot/profile.json`, committed by the user.

## 4. Save

```
sh {scripts}/run config.py write --from defaults --set 'language="en"' --set 'branch_template="feature/{slug}"' --set 'verify=[{"name": "tests", "cwd": ".", "run": "make test"}]'
```

Always `--set 'language="<code>"'` with the language of step 0 (`en`, `zh-Hant`, `ja` ...): it stays on this machine,
also with a shared profile. Then one `--set key=<JSON>` for each value that differs from the defaults. On a
re-run use `--from profile`. (`--scope shared` when chosen; then tell the user to commit `.autopilot/profile.json`.) A
refusal lists the problems: fix the draft and write again.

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
- **github**: when doctor names another account that can write here, offer: use it for this project
  only (Recommended): the start line doctor gives, which goes into the first-flight steps and the
  profile's `notes` / switch the whole machine: `gh auth switch --user <account>`. A sign-in needs the
  user: ask them to type `! gh auth login` here, and wait.
- **verify**: a tool that is missing: install it the way the project's README says, or change the
  check to one that runs here (a container, a server).
- **worktrees, origin, history, remote**: say what is wrong and offer the fix doctor names.

Run doctor again until only things the user chose to leave are left, then keep the state, so
that later runs can tell what changed:

```
sh {scripts}/run doctor.py --remember
```

## 6. The first flight

End with a guide the user can follow without knowing anything else, in their language. First two or
three lines: what was set, the rehearsal's answer ("runs go without a click", or which step will
wait and why), and anything left open with its fix. Then these numbered steps, every line to type in
its own code block, filled in for this project, with nothing left for them to work out:

1. **Start fresh**, when permission rules were added or another account is used: `/clear` is enough
   for the rules; for the account, quit and type `cd <this folder>` and doctor's start line.
2. **Take off**: one line to paste. A request that was refused earlier in this conversation because
   nothing was set up: that request, word for word. Otherwise a small, real example you noticed in
   this project (a missing test, a rough message), as `/autopilot:quick ...`, and say it is an example.
3. **What they will see**, within about half a minute: a plane on a row above their status line, one
   stop per story, and who is at work beside the moving word. It shows in a terminal only. They can leave
   the computer. On a laptop: keep it awake (macOS: `caffeinate -i`). No plane: the run goes on all the
   same; to get it, quit, then `claude update` and `claude --continue` in this folder.
4. **When they come back**: the report starts with what they need to do; often nothing but deciding on
   the merge. The plane stays until they have seen it and written something.

Then a short list to keep:

- `/autopilot:quick <change>` one change · `/autopilot:full <idea>` an idea, planned and built story
  by story · `/autopilot:fix <issues, a label, a list>` one pull request per bug;
- always start Claude in this project's folder; another project needs its own `/autopilot:init`;
- to stop a run: Esc, then "stop the run"; to go on after an interruption: "continue", in a new terminal
  after `claude --continue` in this folder;
- `/autopilot:status` where things are, `/autopilot:doctor` when something stops, `/autopilot:init`
  again to change an answer;
- new versions come by themselves only when that is turned on, once on each machine: `/plugin`, **Marketplaces**,
  `autopilot-bright`, **Turn on auto-update**. Without it a run says when one is out;
- the plane: `flight.enabled` and `flight.motion` in the profile.
