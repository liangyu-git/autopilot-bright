# How autopilot works

The details behind the [README](../README.md).

- [The team](#the-team)
- [What it does only with your yes](#what-it-does-only-with-your-yes)
- [Setting up](#setting-up)
- [What each run does](#what-each-run-does)
- [The plane, in detail](#the-plane-in-detail)
- [Where things live](#where-things-live)
- [Settings](#settings)
- [How a run stays unattended](#how-a-run-stays-unattended)
- [Staying on track, spending fewer tokens](#staying-on-track-spending-fewer-tokens)
- [Develop](#develop)

autopilot is one plugin and needs no other skills or frameworks. Its skills are `/autopilot:<name>`; the repository and the marketplace are `autopilot-bright`.

## The team

| Role | Owns |
|---|---|
| 🛫 Captain | The run: stages, state, the pull request, the report |
| 🧭 PM (product manager) | The PRD (the written plan) and scope |
| 🦉 Advisor | A critique of each PRD against the product as it exists; decides nothing |
| 📋 PO (product owner) | Epics, stories, acceptance criteria, replanning |
| 🎨 UX Designer | Screens, states, interaction, copy |
| 📐 Architect | Technical design, APIs, data, shared code |
| 💻 Developer | Each story and its tests |
| 🔍 Reviewer | An independent review of every change |
| 🐞 QA | Reproducing bugs, root causes, proving fixes |

Roles go by their job. To give them names, say so to `init`: `/autopilot:init captain=Ava, dev=Kim 🦊`. Icons are single emoji that every terminal draws two columns wide; `icons: ascii` shows `[Name]` instead.

When a step would ask you something, the role that owns that kind of decision decides, and the decision goes into the run's decisions log. The pull request lists every decision, the ones a person should confirm first.

## What it does only with your yes

A run that needs one of these asks at its start, while you are still there, once for everything. Say yes in your own words at any time and the run goes on with it; the pull request lists what you allowed. What turns up later is left out, the rest is finished, and the report asks.

- Merge. It asks at the end of a run and merges only the pull request you said yes to. You can also say so beforehand: "merge it when CI is green".
- Deploy, push to your base branch, use production data or an account of yours. Pull requests open as drafts and become ready for review once they are verified.
- Spend money: metered calls, real paid jobs. With your yes it makes as few as prove the work, and the report says how many.

For paid calls and deploys the answer can be kept for the project: `paid_calls` and `deploy` are `ask`, `allowed` or `never`.

And what it does not do:

- Guess an API it has no source for. It skips that part and says so.
- Change your repository's hooks or shared settings, or bypass a guard.
- Touch your own checkout: every task has its own git worktree, removed when the pull request is verified. Two exceptions, and neither changes work of yours that is not saved: when you ask for more on a branch you are looking at, your folder keeps its files but lets go of the branch, because git gives a branch to one folder only; and after a merge you said yes to, your folder is brought up to date and the merged branch deleted, unless you say `only merge`.

## Setting up

Every project is set up once, by you: a run in a project without a setup stops and says so. `/autopilot:init` first asks which language you want, unless your own words, an earlier setup or Claude Code's language setting tell. Then it scans the repository and shows what it found. A folder that is no git repository yet, or not on GitHub, can become one there: with your yes, `init` makes a private repository and a first commit, and helps you sign in. In the common case you answer one screen of two or three questions, each with a recommended answer:

1. use the detected settings, see every one of them first, or type what to change (branch names, names for the roles, where records are kept);
2. whether to add the narrow permission rules that let runs go without prompts;
3. only when it found no tests: how the project is tested. "Not yet" is an answer: the first run adds a first test.

Then it checks the machine and offers to fix what is missing: the commit email, a GitHub account that can write here (for this project only, or the whole machine), a tool your tests need. It ends when runs can go, or says what is left.

Things change later. Every run first checks, in a few seconds, what it depends on. When a run cannot work (no network, the base branch is gone), it says why and how to fix it before it makes anything. When something only looks different since `init` (another commit email, a new hook, new test commands), it tells you once and carries on.

Once a day in each project, the start of a run also looks on GitHub whether a newer autopilot is out, and tells you how to get it. It never updates by itself, never waits more than a few seconds, and says nothing when GitHub does not answer. `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` turns the look off.

## What each run does

- **`quick`**: its own worktree, a short plan, the change with its tests, every check you use, an independent review, screenshots when something visible changed, the pull request, CI.
- **`full`**: a PRD with a critique, UX and technical design, epics and stories, every story built and reviewed, one whole review, one pull request. Feedback on that pull request runs in change mode: only what changed is planned and built again.
- **`fix`**: for each bug a test that fails because of it, the root cause, the fix, a review, its own pull request. Bugs can be issue links or numbers, a label or a search, a pull request that adds bug documents, a Markdown list, or words. Bugs in different areas of the code are fixed side by side.
- **`merge`**: merges the pull requests you name, one after the other: the commit message in your repository's format, a conflict with the one before solved, checked and tested by CI again. Then it deletes their branches and brings your folder up to date. Plain words (`merge #12`) start it too. Claude Code still asks you once per merge outside auto mode, because no rule of autopilot allows one.

## The plane, in detail

- **A stop is a story** (a bug, in `fix`); one change without stories is a direct flight. The plane passes a stop only when the work is done; in between it only creeps on, because nobody knows how long a story takes.
- **Turbulence**: a check failed and is being fixed. **Holding**: waiting for CI, with the time; once every check there has passed, it says that it only makes sure no more start (under a minute when every workflow of the repository has reported, else up to three). **✕ (skipped)**: a part that needs something from you; the run flew on and the report says what to send. **🔔**: decisions the team made that you may want to look at; the run does not wait for them. Type `decisions` to have them told one by one. Say which are fine ("all fine", "D-1 and D-3 are fine") and the number goes down; say what you want otherwise and it is changed.
- **Paused**: you interrupted it, an error ended the turn, or you started Claude Code again on a run that was open; it says what to type to go on.
- **Stopped, as you asked**: nothing is needed of you. Give the same request again to go on.
- **Stopped, needs you**: it cannot go on without you. The reason is shown beside it, and the report gives the line to type. The run is over until you give the request again.
- The line that animates while Claude works names who is at it: `💻 Developer · building · import…`.
- **It waits for you.** After landing it stays until you have seen it and sent a message. When the window was in the background, the applause waits too.
- It never changes your `statusLine` setting, gives way when your own lines fill the space, and fits any width. It moves to the session that goes on with the run.
- It speaks English, Traditional Chinese and Simplified Chinese; for any other language it uses English. More languages come once a native reader has reviewed every phrase.
- It needs a terminal, autopilot 0.3.0 or later, and a Claude Code with plugin modules (seen working on 2.1.354 and 2.1.355). `claude --version` and `claude plugin list` show both.
- **After `/plugin install` it is there at once**, without a restart. A Claude Code that was already open when autopilot was installed elsewhere needs `/reload-plugins`; `/clear` does not load a plugin.
- **A run that started without it gets it back**: quit, then `claude --continue` or `claude --resume` in the project's folder. A run that is over by then shows its landing.
- It is there but does not move: reduced motion is on in Claude Code's `/config`, or `flight.motion` is `false`.

## Where things live

| What | Where | In git? |
|---|---|---|
| Your answers (the profile) | `.git/autopilot/profile.json`, or `.autopilot/profile.json` to share with your team | only the shared one |
| A run's PRD, design, epics, stories, decisions | `.autopilot/runs/<slug>/` on the task branch | no: `.git/autopilot/runs/` keeps them, and the pull request's text says what matters. With `commit_artifacts` `true` they are committed and stay in the project after the merge |
| Task worktrees | `~/<repo>-autopilot/<slug>` | no |
| Permission rules and the token saver from `init` | `.claude/settings.local.json` | no |
| Open runs (for the keep-going and compaction hooks) | `.git/autopilot/active/` | no |
| What the plane shows | `.git/autopilot/flights/` | no |

## Settings

`/autopilot:init` changes any of them in words. They are kept in the profile:

| Key | What it sets |
|---|---|
| `user`, `base_branch`, `branch_template`, `fix_branch_template` | Whose branches, from which branch, and what they are called |
| `language` | What autopilot speaks when a command comes without words of yours; otherwise it follows what you write. Yours alone, never in the shared profile |
| `commit` | Commit format, sections, examples, whether there is a text below the title (`body`: `useful` or `never`), and whether an AI trailer is allowed. `forbidden` also keeps AI and roles out of the text of pull requests |
| `merge` | The merge `method`, and the `policy`: `ask` (the question comes in the report), or `after-ci` (it comes at the start, and the run merges once CI is green) |
| `paid_calls`, `deploy` | `ask` (a run asks at its start when it needs one), `allowed`, or `never` (left out without a question) |
| `pr` | Draft (`true`: until everything is verified; `"keep"`: until you mark it ready; `false`: never), language, title suffix, template, `pictures` (screenshots are uploaded to a ref of their own, `refs/autopilot/pictures/`, so that the pull request can show them; `false`: they stay on this machine), and who to mention for which area |
| `rules_files` | The repository's own rules, read before every run |
| `verify` | The checks a run must pass: name, folder and command |
| `serve` | How the project shows its pages on this machine, for screenshots: folder, command and address |
| `ci` | Whether to wait for the checks, a command of your own, the longest wait |
| `worktree_dir`, `worktree_setup`, `worktree_copy` | Where tasks are built, what is installed there, which untracked files are copied in |
| `docs_to_update` | Documents to keep in step with the code |
| `team`, `icons` | Names and icons you gave the roles (nothing is saved while they go by their job), or `ascii` |
| `output_dir`, `commit_artifacts` | Where the records are, and whether they go into the pull request |
| `goal` | Keep going until done, and the most times without progress |
| `token_saver` | When to compact, in percent; 0 is off |
| `flight` | The plane: `enabled`, `motion`, and your own `words` for one `language` |
| `notes` | Anything every run should know |

## How a run stays unattended

- Commands are written so a repository guard can see they are safe: pushes name their destination (`git push -q -u origin HEAD:<task branch>`), API reads are literal, pull request bodies come from files.
- `init` and `doctor` run every command form through your repository's PreToolUse hooks and report the ones that would stop a run (`scripts/rehearse.py`). That covers the kinds of command autopilot uses; what a project needs beyond them may still ask. In Claude Code's auto mode that is rare, because Claude Code decides about such a command itself; in the other modes the run waits at it until you answer, so auto mode suits leaving the computer best.
- When a prompt does come while a run is open and nobody answers, the terminal rings and its title says which run waits. The report says when that happened and for what, and `/autopilot:doctor` shows each command whole. In tmux the bell comes through, the title only with `allow-passthrough on`.
- Screenshots go through one script (`scripts/look.py`) that opens only pages on this machine and files of the checkout, in a browser profile it throws away. The pictures are pushed beside your branches, never onto one, and only the text of the pull request points to them.
- Optional allow rules cover only reads, commits, pushes to autopilot's own branches, pull request commands, editing in autopilot's own folders, starting your app (`serve`), the plugin's scripts and your verify commands; a test command that a run adds later joins them when you allowed your tests. No push to the base branch is among them, and three rules make Claude Code ask about pushes that only look like autopilot's own (two targets, a forced one, one that names the base branch after a colon). All of them hold in your own sessions in this project too. Nothing that merges, and nothing that throws your work away: the plugin's scripts remove only a task's own worktree, and only when its work is pushed.

## Staying on track, spending fewer tokens

- **Keep going until done.** Like Claude Code's `/goal`, the plugin's Stop hook keeps the session that conducts a run working until the run is finished or hits a hard stop. It checks a file, not a model, so it costs no extra tokens. It gives up after `goal.max_continues` blocks without progress, and lets the session rest while a background command such as CI is running.
- **Checkpoint every stage.** Each stage ends with its documents on disk and the next step written into the run's state. Compaction can happen at any moment without losing anything: afterwards, and after `claude --continue`, the plugin tells the session which run, stage and next step it was on.
- **Compact early.** `init` sets `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50` in your local settings (turn it off with `token_saver.compact_at_percent: 0`), so long runs carry half the context. Claude Code does not let a plugin run `/compact` itself; compacting earlier is the documented way.
- **Heavy work in subagents.** Each story's build, each review and each critique runs in a subagent that returns a short summary, so the conductor's context stays small.
- **No terminal at all:** `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p "/autopilot:full <idea>" --permission-mode auto`. The setting lets Claude Code wait for a subagent that builds longer than ten minutes.

## Develop

```
python3 -m unittest discover -s tests -v
claude plugin validate .
claude plugin test .
node docs/demo/make.mjs --check
```

The demos in the READMEs are drawn by the plugin's own strip: after a change to `hooks/flight` or `docs/demo`, run `node docs/demo/make.mjs` (Node 22.18 or later, no packages). `README.md` is the original; a test keeps the translations in `docs/` in step with it.
