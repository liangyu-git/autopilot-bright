# autopilot

Hand Claude Code a change, an idea or a list of bugs, and walk away. A small named team plans
it, builds it, reviews it and verifies it, and you come back to draft pull requests with every
decision written down. You decide whether they merge.

It learns your repository's own workflow when you install it, so it commits, branches, tests
and opens pull requests the way your team already does. Then it rehearses every command a run
will use against your repository's Claude Code hooks, so a run does not stop halfway to wait for
a click.

One plugin, `autopilot` (its skills are `/autopilot:<name>`; the repository and marketplace are
`autopilot-bright`), no other skills or frameworks to install. Needs git,
[gh](https://cli.github.com) and [uv](https://docs.astral.sh/uv); `init` offers to install uv, and uv
brings Python when the machine has none.

## Install

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

Then start Claude in the folder of the project it should work on, and set it up once:

```
cd <your project>
claude
/autopilot:init
```

It tells you what it is going to do, asks, checks, and ends with your first command ready to paste.
Every project is set up once, by you: a run in a project without a setup stops and says so.

`init` scans the repository and shows what it found. In the common case you answer one screen
of four questions, each with a recommended answer:

1. use the detected settings as shown, or review them;
2. the branch names autopilot uses (for example `dev/{user}/autopilot-{slug}`);
3. the default team, or your own names;
4. whether to add the narrow permission rules that let runs go without prompts.

Then it checks the machine and offers to fix what is missing: the commit email, a GitHub account
that can write here (for this project only, or the whole machine), a tool your tests need. It ends when runs can go, or says what is left.

Things change later. Every run first checks, in a few seconds, what it depends on. When a run
cannot work (no network, the base branch is gone), it says why and how to fix it before it makes
anything. When something only looks different since `init` (another commit email, a new hook,
new test commands), it tells you once and carries on.

## Use

| Command | What you get |
|---|---|
| `/autopilot:quick <change>` | One change (a screen tweak, a new field, a small feature) as one reviewed, verified draft pull request. |
| `/autopilot:full <idea>` | A PRD with a critique, UX and technical design, epics and stories, every story built and reviewed, one pull request. Send feedback later and it runs change mode on the same pull request. |
| `/autopilot:fix <bugs>` | One pull request per bug, each with a failing test first and its root cause. Bugs can be issue links, a label, a pull request that adds bug documents, a Markdown list, or words. Run it again to pick up new bugs and answer review comments. |
| `/autopilot:status` | The profile, the team, every task in progress and its stage, open autopilot pull requests. |
| `/autopilot:doctor` | Checks that runs can go unattended here, and how to fix what cannot. |
| `/autopilot:update` | Brings the profile up to date after a plugin update. |

## The flight strip

While a run is open, one row above your own status line shows where it is:

```
🛫 ━━━━● export ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ import ────○ share ────🏁  1/3 stops  🔔 2 for you to confirm
```

- **A stop is a story** (a bug, in `fix`); one change without stories is a direct flight. The
  plane passes a stop only when the work is done; in between it only creeps on, because nobody
  knows how long a story takes.
- **Turbulence**: a check failed and is being fixed. **Holding**: waiting for CI, with the time.
  **✕ (skipped)**: a part that needs something from you; the run flew on and the report says what
  to send. **🔔**: decisions the team made that you should look at; nothing waits for them.
- **Paused**: you interrupted it or an error ended the turn; it says what to type to go on.
- The line that animates while Claude works names who is at it: `💻 Jack · building · import…`.
- **Stop a run**: Esc, then write "stop the run". Giving the request again picks it up.
- **It waits for you.** After landing it stays until you have seen it and sent a message. When
  the window was in the background, the applause waits too.
- It never changes your `statusLine` setting, gives way when your own lines fill the space, fits
  any width, and speaks English and Chinese (any other language gets English).
- Turn it off with `"flight": {"enabled": false}` in the profile; `"motion": false` keeps it
  still. It needs a terminal and a Claude Code with plugin modules (seen working on 2.1.354).

## The team

| Role | Default | Owns |
|---|---|---|
| Captain | 🛫 Bright | The run: stages, state, the pull request, the report |
| Product manager | 🧭 Nora | The PRD and scope |
| Product advisor | 🦉 Hugo | A critique of each PRD against the product as it exists; decides nothing |
| Product owner | 📋 Iris | Epics, stories, acceptance criteria, replanning |
| UX designer | 🎨 Mia | Screens, states, interaction, copy |
| Architect | 📐 Vivianne | Technical design, APIs, data, shared code |
| Developer | 💻 Jack | Each story and its tests |
| Reviewer | 🔍 Charlie | An independent review of every change |
| QA | 🐞 Sam | Reproducing bugs, root causes, proving fixes |

Rename any of them at `init`. Icons are single emoji that every terminal draws two columns
wide; `icons: ascii` shows `[Name]` instead.

When a step would ask you something, the role that owns that kind of decision decides instead,
and the decision goes into the run's decisions log. The pull request lists every decision, the
ones a person should confirm first.

## What it will never do

- Merge, deploy, or push to your base branch. Pull requests open as drafts.
- Spend money: no API keys, no metered calls, no real paid jobs.
- Guess an API it has no source for. It skips that part and says so.
- Change your repository's hooks or shared settings, or bypass a guard.
- Touch your own checkout: every task has its own git worktree, removed when the pull request
  is verified.

## Where things live

| What | Where | In git? |
|---|---|---|
| Your answers (the profile) | `.git/autopilot/profile.json`, or `.autopilot/profile.json` to share with your team | only the shared one |
| A run's PRD, design, epics, stories, decisions | `.autopilot/runs/<slug>/` on the task branch | yes, in the pull request; in a public repository no: `.git/autopilot/runs/` keeps them (`commit_artifacts`) |
| Task worktrees | `~/<repo>-autopilot/<slug>` | no |
| Permission rules and the token saver from `init` | `.claude/settings.local.json` | no |
| Open runs (for the keep-going and compaction hooks) | `.git/autopilot/active/` | no |
| What the flight strip shows | `.git/autopilot/flights/` | no |

## How a run stays unattended

- Commands are written so a repository guard can see they are safe: pushes name their
  destination (`git push -q -u origin HEAD:<task branch>`), API reads are literal, pull request
  bodies come from files.
- `init` and `doctor` run every command form through your repository's PreToolUse hooks and
  report the ones that would stop a run (`scripts/rehearse.py`).
- Optional allow rules cover only reads, commits, pushes to autopilot's own branches, pull
  request commands, the plugin's scripts and your verify commands. Nothing that merges or deletes.

## Staying on track, spending fewer tokens

- **Keep going until done.** Like Claude Code's `/goal`, the plugin's Stop hook keeps the
  session that conducts a run working until the run is finished or hits a hard stop. It checks a
  file, not a model, so it costs no extra tokens. It only watches the session that works on the
  run (go on in another one, and that one takes the run over), gives up after `goal.max_continues` blocks without progress, and lets the session rest
  while a background command such as CI is running.
- **Checkpoint every stage.** Each stage ends with its documents committed and the next step
  written into the run's state. Compaction can happen at any moment without losing anything:
  afterwards, and after `claude --continue`, the plugin tells the session which run, stage and next
  step it was on.
- **Compact early.** `init` sets `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=50` in your local settings
  (turn it off with `token_saver.compact_at_percent: 0`), so long runs carry half the context.
  Claude Code does not let a plugin run `/compact` itself; compacting earlier is the documented
  way.
- **Heavy work in subagents.** Each story's build, each review and each critique runs in a
  subagent that returns a short summary, so the conductor's context stays small.
- **No terminal at all:** `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p "/autopilot:full <idea>" --permission-mode auto`.
  The setting lets Claude Code wait for a subagent that builds longer than ten minutes.

## Develop

```
python3 -m unittest discover -s tests -v
claude plugin validate .
claude plugin test .
```

## Acknowledgements

The way the team splits planning into PRD, design, epics and stories is inspired by the
[BMad Method](https://github.com/bmad-code-org/BMAD-METHOD). autopilot is an
independent project, not affiliated with or endorsed by BMad Code, LLC, and contains none of its
code.

## License

MIT
