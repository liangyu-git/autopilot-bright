---
name: init
description: Sets autopilot up in the current repository. Scans how the repository works (commit format, branch names, base branch, merge method, CI, test commands, rules files, Claude hooks), asks the user only what it cannot tell, with a recommended default for everything, names the team, saves the profile, adds the permissions unattended runs need, and rehearses every command a run will use against the repository's hooks. Use when the user says "set up autopilot", "init autopilot", "configure autopilot", or before the first run in a repository; also to change the answers later, and to take autopilot out of a project.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status), Bash(git rev-parse --show-toplevel)
---

# Set up autopilot in this repository

The goal: after this, the user can start `/autopilot:quick`, `:full` or `:fix` and walk
away. Ask as little as possible: after the language, every question has a recommended answer first,
and a user who accepts every recommendation answers one more screen of two or three questions
(and once whether uv may be installed, when it is missing).

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`.

## 0. The language, before anything else

`/autopilot:init` alone does not tell which language the user speaks. Write nothing to them, and ask nothing else, until you
know. The first of these that tells:

1. words of their own: with the command, or earlier in this conversation;
2. `language` in what `sh {scripts}/run -q config.py show` prints (nothing, "no profile" or null: not known);
3. the language they set for Claude Code, when your instructions name one.

Nothing else tells: not the project's files, its commit messages, its rules, nor the user's name. None of the three does: ask, with
one `AskUserQuestion` and nothing before it. The question is
"Which language do you want to use? 要使用哪一種語言？", with the options `English`, `繁體中文`, `简体中文` and
`日本語`, each described in its own language and none recommended. The question's text also says that another one can be typed
(`한국어, Español, Français, Deutsch ...`), without naming the entry of the screen for it. With nobody to answer: English.

Everything from here on is in that language, with the words of `{refs}/rules.md`, "Names used below": the welcome, every
question with its options, "(Recommended)" too, the report and the guide at the end. Step 4 saves it. When the user writes in another one later,
follow them.

## 1. Welcome, and a project to work in

`git rev-parse --show-toplevel` tells where this is. This session's folder is the home folder, or the user talks about another
project: stop, with only the three lines to type (`cd <the project's folder>`, `claude`, `/autopilot:init`), and offer nothing
else (rules, "Before anything").

Three short lines before the first command of the scan (a longer text may reach the user only as somebody's summary of it):
"This is about **<project>**, in <folder>. Nothing is set up yet." · "First I look at how the project works; nothing is changed by that.
Then a few questions." · "Nothing is merged, deployed or paid without your yes, and your own files stay as they are."
On a re-run (a profile exists) skip them. In zh-Hant they are, word for word: 「這裡是 **<專案>**，在 <資料夾>。目前還沒有設定任何東西。」
「我先看一下這個專案怎麼運作，這一步不會更動任何東西，然後問你幾個問題。」「沒有你同意，不會合併、部署或花錢；你自己的檔案也會維持原樣。」 In zh-Hans the
same in its own words and characters.

**The folder is not a git repository yet, or has no `origin` on GitHub.** Many users do not know these words. Say in one sentence
what is missing and what it is for ("autopilot works on a copy that is kept on GitHub, where you see every change before it
counts"), and ask once whether you may set it up, naming what you will do: keep versions of this folder (git), with their GitHub name on
each (and an address that shows no real one), sign in to GitHub, make a **private** repository there and copy the files to it.
Yes: do all of it yourself, one step after another:
`git init -b main`; a name and address for this repository only, from the GitHub account (its noreply address); look at the files
first and leave out what must not be published (`.env`, keys, `node_modules`: write a `.gitignore`); the first commit; the sign-in below;
`gh repo create <name> --private --source . --push`. No: stop, and say that autopilot needs it.

**Signing in to GitHub** (`gh auth status` says not signed in): do not send the user to a menu. Start
`gh auth login --hostname github.com --git-protocol https --web` yourself in the background, read the one-time code and the address
from its output, and write both to the user: "Open https://github.com/login/device, type the code ABCD-1234, and say yes there. I go on by
myself." It ends when they are done; then `gh auth setup-git`, so that git can push. No code appears, or it fails: ask them to run
`gh auth login` in a terminal of its own and to write when it is done. They want to do it later: carry on, and say in the report that no run
can open a pull request until then.

Write each command on its own, with the paths written out: no variables, no `;` chains. That is
what lets them run without a prompt. First the tool:

- `sh {scripts}/run --which` finds [uv](https://docs.astral.sh/uv), which runs the plugin's
  scripts and brings a Python when the machine has none. `none`: ask once, "autopilot runs
  its scripts with uv, a small free program. Install it?" Options: install it (Recommended): `sh {scripts}/run --setup`
  runs uv's official installer for this user, no root / I install it myself: say how
  (only the line for this system: `brew install uv` on macOS, `winget install astral-sh.uv` on Windows, else the site) and stop here.

```
sh {scripts}/run scan.py --save
sh {scripts}/run config.py defaults
```

The first prints and keeps the scan, the second prints the profile recommended from it. When
`sh {scripts}/run config.py show` already prints a profile, this is a re-run: start from that
profile instead, and ask only what the user wants to change, and run
`config.py permissions --apply` again when they had said yes to the rules (some may have been removed). They want autopilot out of this project: see "Remove" below.

Read every file in the scan's `rules_files` yourself. They may state rules the scan cannot
parse: a branch pattern in prose, "PRs in English", where tests must run (a container, a server
over SSH), files that must never be committed, a CI command, what a commit must hold. Fold what they say into the draft
(for example a `verify` entry `{"name": "api tests", "cwd": ".", "run": "docker compose run --rm api pytest"}`
or `ci.command`), and note each one as "from <file>". They ask for something below a commit's title: `commit.body` is `useful`.

Check one of them by eye every time: **are tools kept off this machine** (they run only in a container
or on a server)? The scan's `rule_hints.never_on_host` is true only for the plainest wording. Missed:
take the commands that would run here out of `verify`, `serve` and `worktree_setup`, and use the ones the rules
name. Heard where there is no such rule: put them back.

## 2. Show what matters

At most six lines, in words a person who never used git can follow; the names of settings do not belong here. Only what holds here:

- **language**: <the language>; to change it, say so;
- **where the work happens**: in a copy with a folder of its own (<folder>), on branches called `<example>`; it ends as a pull request (a proposed
  change you can look at) into `<base>`, whose title ends with "(autopilot)";
- **how it knows that a change works**: the commands, or "I found no way to test this project, so nothing would prove that a change works; the
  first flight adds a first test";
- **your rules**: what it took from the rules files, with the file's name;
- **not sure about**: each `?` item (a finding with medium or low confidence that changes what a run does, or a rule of the
  project that no setting can follow to the letter, such as `bugfix/<topic>` where autopilot needs the bug's number) in one sentence. None: leave the line out;
- **what it adds**: your answers go into `.git/autopilot`, where nobody else sees them, and one or two lines into `.git/info/exclude`, git's
  list of files to leave alone on this computer; nothing is added to the project's files.

## 3. Ask: one screen

One `AskUserQuestion` call, the recommended option first and marked so in their language. The screen may hide what stands above it, so
each question says in its own text what is being agreed to.

1. **Settings**: "Use these settings?", with the lines of §2 that matter most in half a sentence each, in the same plain words (no base branch, squash
   or commit format for somebody who had no git until now; for others `<base>`, branches `<example>`, tests `<commands>`).
   Options: use them (Recommended) / show me every
   setting first / change something: I type what. With "not sure about" items the question names them.
2. **Permissions**: "While you are away nobody can click. Allow the commands autopilot itself uses, in this project?" Options:
   - yes, add them (Recommended): "reading, editing in its own folder, committing, pushing to its own branches, pull requests, your tests (also those
     the first flight adds), starting your app, and autopilot's own scripts; nothing that merges or deletes your work. No push to `<base>` is
     among them. They go into `.claude/settings.local.json`, which stays on this computer, and hold in your own sessions here too. Should your project need another
     command, the run waits at it and the terminal rings";
   - no, I answer the prompts: "a run stops at each until somebody clicks".

   When your instructions say that auto mode is on, say it in the question: "In auto mode, which is on now, Claude Code rarely
   asks. The rules count whenever it is
   off."
   With `token_saver` on, one plain sentence more: "In this project Claude Code will also sum up a conversation when half of its room is
   used, not when it is full; that makes long runs cheaper."

3. Only when no command that tests was found: "How is this project tested?" Options: a command its README or CI
   hints at / not yet, the first flight adds a first test (Recommended when there is no hint). Their own command can be typed;
   say "type it", and name no entry of the screen, for Claude Code names them.

The branch names, the team's names and where records are kept are settings like the others: no questions of their own.

Then, only as chosen:

- **Show me every setting**: one numbered table: what, the value, where it came from, and "sure" or "please check" in words, no signs. In it: base
  branch · branch names, for changes and for bugs · commit format (title; what stands below it, or only a title; the line
  "Co-Authored-By: Claude" under it, yes or no: who wants
  only a title is told that this line stays unless they say no) · how a merge is
  done (one commit for the whole change, or all of them) · pull request (draft until it is verified, then marked ready; or it
  stays a draft for you to mark:
  `pr.draft` `"keep"`; its language, title suffix, template; screenshots uploaded beside the branches, so that it can show them:
  `pr.pictures`) · tests · how pages are shown for screenshots (`serve`) · waiting for CI · the
  folder for the work, what is copied and installed there · documents kept current · records of a run (only on this computer; or in the
  pull request, and then they stay in the project after the merge: everybody who can read the repository can read them) · names of the roles
  (`{refs}/team.md`) · paid services and deploys (asked each time) · works on until it is done, and gives up after <n> tries in a
  row that change nothing · makes room in the
  conversation early (`token_saver`: Claude Code sums it up at <n>% instead of when it is full, in every session in this project)
  · the plane. Then one
  question: "Use all of it?" Options: yes (Recommended) / change something: I type which numbers, and how.
- **Change something**: they type it in their own words ("3: feature/..., the developer is called Kim 🦊"). Change those, show only the
  changed lines, and go on; no more questions about the rest. A branch template takes `{user}`, `{slug}`, `{type}`; the one for bugs
  follows with `fix-{id}`. A role's name may be any text, saved as `--set 'team.captain.name="Ava"'`; an icon must pass the check
  `config.py write` makes (one emoji that terminals draw two columns wide): when one fails, say so and suggest a close one that
  passes. `icons: ascii` shows `[Name]` for terminals without emoji. An answer no setting can hold goes into `notes`, which every run reads; never
  say yes to a wish and then drop it.
- **The whole team** (only when they ask for it): `.autopilot/profile.json`, committed by the user.

## 4. Save

```
sh {scripts}/run config.py write --from defaults --set 'language="en"' --set 'branch_template="feature/{slug}"' --set 'verify=[{"name": "tests", "cwd": ".", "run": "make test"}]'
```

Always `--set 'language="<code>"'` with the language of step 0 (`en`, `zh-Hant`, `ja` ...): it stays on this machine,
also with a shared profile. Then one `--set key=<JSON>` for each value that differs from the defaults. On a
re-run use `--from profile`. (`--scope shared` when chosen; then tell the user to commit `.autopilot/profile.json`.) A
refusal lists the problems: fix the draft and write again. "The first flight adds a first test": also
`--set 'notes="No tests yet: the first run adds the first one and saves its command in verify."'`; a command that runs 0 tests is not saved as
a test before there is one.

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
why; never change the repository's hooks. A `STOP` "no allow rule" when the user chose to answer the prompts themselves is no error: say
once that a run will wait at such steps.

For what doctor finds, make one `AskUserQuestion` call (multi-select, every fix you can do
yourself marked as recommended), then do the chosen ones. With nobody to answer, change nothing on
the machine: list each finding with its fix in the report.

- **identity, email**: the address to commit with. Offer the ones this repository's history
  already uses for this person, and the GitHub noreply address of the account; set it with
  `git config user.email <address>` for this repository only. In a public repository an address
  stays in the history for good.
- **github**: when doctor names another account that can write here, offer: use it for this project
  only (Recommended): the start line doctor gives, which goes into the first-flight steps and the
  profile's `notes` / switch the whole machine: `gh auth switch --user <account>`. A sign-in: as in step 1.
- **verify**: a tool that is missing: install it the way the project's README says, or change the
  check to one that runs here (a container, a server).
- **worktrees, origin, history, remote**: say what is wrong and offer the fix doctor names.

Run doctor again until only things the user chose to leave are left, then keep the state, so
that later runs can tell what changed:

```
sh {scripts}/run doctor.py --remember
```

## 6. The first flight

End with a guide the user can follow without knowing anything else, in their language. All of it fits one screen: 30 lines at most, so
no explanation twice, and none for what has not gone wrong. First two or three lines: what was set and where it was written
(`.git/autopilot`; the rules and `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` in `.claude/settings.local.json`, kept out of
git by the lines that `config.py` printed for `.git/info/exclude`: name that file too; the folder for the work; uv, when you
installed it), and anything left open with its fix. About prompts say only
what the rehearsal can know: "none of the <n> kinds of command autopilot uses stops for a click here. Should your project need
another one, the terminal rings
and the run waits", or which step will wait and why. Then these numbered steps, every line to type in
its own code block, filled in for this project, with nothing left for them to work out:

1. **Start fresh**, when permission rules were added or another account is used: `/clear` is enough
   for the rules; for the account, quit and type `cd <this folder>` and doctor's start line.
2. **Take off**: one line to paste. What the user already wanted, in this conversation or in the words they gave with the
   command: that request, word for word. Otherwise a small, real example you noticed in this project (a rough message, a missing hint), as
   `/autopilot:quick ...`; say that it is an example and that a wish of their own goes in the same place. Not something in the scan's
   `open_issues`: for one of those the line is `/autopilot:fix #<n>`.
3. **What they will see**, within about half a minute: a small plane in the line above the status line at the bottom, which says what is being done.
   It shows in a terminal only. They can leave the computer; keep it awake (macOS: `caffeinate -i` in another terminal). The terminal rings when it is
   over or needs them.
4. **When they come back**: the report starts with what they need to do; often nothing but deciding on
   the merge. The plane stays until they have seen it and written something.

Then a short list to keep:

- `/autopilot:quick <change>` one change · `/autopilot:full <idea>` an idea, planned and built in small
  parts · `/autopilot:fix <issues, a label, a list>` one pull request per bug;
- always start Claude in this project's folder (`cd <this folder>`, then `claude`); another project needs its own `/autopilot:init`;
- to stop a run: write "stop the run", at any time; to go on after an interruption: "continue", in a new terminal
  after `cd <this folder>` and `claude --continue`;
- `/autopilot:status` where things are, `/autopilot:doctor` when something stops, `/autopilot:init`
  again to change an answer, turn off the plane, or take autopilot out of this project;
- new versions come by themselves only when that is turned on, once on each machine: `/plugin`, **Marketplaces**,
  `autopilot-bright`, **Turn on auto-update**. Without it a run says when one is out.

## Remove

"Remove autopilot from this project": `sh {scripts}/run config.py remove` shows what would go and what stays. A run that is still there is finished or dropped as they decide,
after they answered, not before. Tell the user both in plain
words, every line of it, ask once, then `sh {scripts}/run config.py remove --apply`. Offer to delete what stays only when it is
named and they said yes to it: branches
whose pull request is merged, nothing else. When it is done, the
last answer names again what stays on this machine and on GitHub, each with its path. Last, the lines that remove the plugin itself, in a terminal:
`claude plugin uninstall autopilot@autopilot-bright`, `claude plugin marketplace remove autopilot-bright`.
