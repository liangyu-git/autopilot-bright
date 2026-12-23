<div align="center">

<img src=".claude-plugin/icon.png" width="96" alt="">

# autopilot

**Hand Claude Code an idea, a change or a list of bugs, and walk away.**<br>
A small team plans, builds, reviews and tests it. You come back to a pull request, and you decide whether it merges.

**English** · [繁體中文](docs/README.zh-Hant.md) · [简体中文](docs/README.zh-Hans.md) · [日本語](docs/README.ja.md) · [한국어](docs/README.ko.md) · [Español](docs/README.es.md) · [Français](docs/README.fr.md) · [Deutsch](docs/README.de.md)

<img src="docs/demo/en.svg" width="702" alt="Demo: a request is typed, a plane flies past three stops above the status line, and a tested pull request is waiting at the end.">

</div>

## What you get

| You type | You come back to |
|---|---|
| `/autopilot:quick <change>` | One change as one pull request, reviewed and tested. |
| `/autopilot:full <idea>` | An idea, planned and built story by story, in one pull request. |
| `/autopilot:fix <bugs>` | One pull request per bug, each with its cause and a test that failed before the fix. |

- **It works the way your repository works**: your commit format, branch names, tests and CI.
- **It asks nothing on the way.** The team decides, and the pull request lists every decision, starting with the ones worth a look.
- **It merges, deploys or spends money only when you say so.** It never touches the files you have open.

## Install

You need [Claude Code](https://code.claude.com/docs), git and the [GitHub CLI](https://cli.github.com), signed in with `gh auth login`. Your project should be a repository on GitHub; if it is not one yet, `init` offers to make it one, private, and helps you sign in. In Claude Code, type:

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

Claude Code then asks where to install it: take the first line, **Install for you**. It works at once, without a restart. If Claude Code was already open in another window, type `/reload-plugins` there.

Then set it up once in each project. In a terminal:

```
cd <your project>
claude
```

And in Claude Code:

```
/autopilot:init
```

It first asks which language you want. Then it reads how the project works, asks two or three questions on one screen (every recommended answer is fine), checks your machine, and ends with a short guide and a first command to paste. If [uv](https://docs.astral.sh/uv), which runs its scripts, is missing, it offers to install it.

## Your first flight

Pick something small and real:

```
/autopilot:quick show a message when the search finds nothing
```

This starts a run. Within about half a minute a plane appears above your status line. Now you can leave. Just keep the computer awake (on a Mac: `caffeinate -i` in another terminal).

## Use

**One change.** A screen tweak, a new field, a small feature:

```
/autopilot:quick add a "copy link" button to the share dialog
```

**An idea.** It writes a short plan, splits it into stories (small pieces that can each be built and tested), then builds, reviews and tests them one by one:

```
/autopilot:full let people export, import and share their notes
```

**Bugs.** Issue numbers or links, a label, a file with a list, or your own words. Run it again later: it picks up new bugs and answers the review comments:

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**Change your mind.** Write what should be different right below the report, and the same pull request is updated. Later, name the pull request, here for one that `full` opened:

```
/autopilot:full PR #12: export to CSV as well
```

**Check and maintain.**

| Command | What it does |
|---|---|
| `/autopilot:status` | Shows the runs, how far each one is, and the open pull requests. |
| `/autopilot:merge #12` | Merges it, deletes its branch and brings your folder up to date. Plain words do the same: `merge #12`. |
| `/autopilot:doctor` | Checks that runs can work here without you, and tells you how to fix what is in the way. |
| `/autopilot:init` | Lets you change your setup answers. |

## The plane

One row above your own status line, only while a run is open:

```
🛫 ━━━━● export ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ import ────○ share ────🏁  1/3 stops  🔔 2 to look at: type “decisions”
```

| You see | It means |
|---|---|
| `●` `○` | A stop is a story (with `fix`, a bug): done, or still ahead. |
| turbulence | A check failed and is being fixed. |
| holding | The pull request is open and waits for CI, or makes sure that no more checks start. |
| `✕` (skipped) | This part needs something from you. The rest flew on, and the report says what it needs from you. |
| `🔔` | Decisions the team made that you may want to look at. The run does not wait for them. Type `decisions` to see them; say which are fine and the number goes down. The report lists them under the same numbers. |
| paused | You interrupted it, or an error did. Type `continue`. |
| stopped, needs you | It cannot go on without you. The reason is shown beside it, and the report gives the line to type. |

The plane speaks English and Chinese; reports and messages come in the language you write in. To turn it off: `/autopilot:init turn off the plane`.

## Coming back, stopping, going on

- **When it has arrived**, the terminal rings. The report starts with what you need to do, often only one thing: decide on the merge.
- **To stop a run**, write `stop the run`, at any time. Give the same request again to go on where it stopped.
- **After an interruption**, write `continue`. In a new terminal, go to the project first (`cd <your project>`), then `claude --continue`.

## When something is wrong

| What happens | What to do |
|---|---|
| It says this project is not set up | `/autopilot:init`, then your request again |
| It says this is not a git repository, or GitHub is missing | `/autopilot:init` in the project's own folder: it offers to set up both |
| It stops and asks for permission | Answer, and it goes on; the terminal rings when nobody does. Then `/autopilot:doctor`, so that it does not happen again |
| It cannot open a pull request | `gh auth login`, with an account that can write to the repository |
| No plane, but the run goes on | Quit, then in a terminal, in the project's own folder: `claude update`, `claude --continue`. The plane comes back; type `continue` if the run waits |
| Anything else | `/autopilot:doctor`, then [open an issue](https://github.com/liangyu-git/autopilot-bright/issues) |

## Update and remove

New versions can come by themselves: type `/plugin`, open **Marketplaces**, choose `autopilot-bright`, then **Turn on auto-update**. Otherwise a run tells you when one is out, and you update by hand.

In a terminal:

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

Start Claude Code again, then type `/autopilot:update` in each project. To remove it, first type `/autopilot:init remove autopilot from this project` in each project: it takes out what it added there and names what stays (branches, pull requests, uv). Then, in a terminal:

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

If you remove the plugin without that, the permission rules and `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` stay in the project's `.claude/settings.local.json`, and autopilot's records in `.git/autopilot`; both can be deleted by hand.

## More

- [How it works](docs/reference.md): the team, where things are kept, every setting, how runs stay unattended and spend fewer tokens.
- [Work on autopilot itself](docs/reference.md#develop).

MIT license. The way the team splits planning into documents and stories is inspired by the [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD); autopilot is an independent project, not affiliated with it.
