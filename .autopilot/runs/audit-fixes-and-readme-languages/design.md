# Technical design

Python scripts stay standard library, Python 3.8+. Facts about Claude Code come from
https://code.claude.com/docs/en/hooks.md and sub-agents.md, read on 2026-12-22.

## Runs hold together

**Which run (R-1).** `tickets.run_dir(None)`: one run in the checkout: that one. More: the run whose
`run.json` `branch` is the current branch; several of those (change mode): the one not `done`, else the
latest `updated_at`. None: the current error, plus the slugs. `status.worktrees` picks with the same
helper, so it moves to `common.py` (callers: `tickets.run_dir`, `status.worktrees`).

**Which session (R-2).** `update_marker` writes the calling session (`CLAUDE_CODE_SESSION_ID`) every time
it is known: whoever records a stage conducts the run. `task.py start` that finds a worktree with an
open marker binds it to the calling session too, so the Stop hook works before the first stage; so do `decide`, `add` and `mark`, never `show`, `next` or `runs`.
A change of session moves the old session's flight file to the new one, so no strip is left behind.
`hooks.json` SessionStart matcher `compact|resume`; the handler is one (`where`), its text the same.
`flight.touch` already follows the session.

**Slugs (R-3).** `common.slug(text)`: lower case, every run of characters outside `[a-z0-9._-]` to one `-`,
trimmed of `-` and `.`, error when empty. Used by `task.py` (start, finish, path), `tickets.py` (new, `--run`, route
stops). The branch template's `{id}` keeps the id as given (ids are case-sensitive in trackers).

**Merged branches (R-4).** In `cmd_start`, when the branch exists and no worktree does: merged if gh knows a
merged pull request for that head whose head commit is the branch's, or, without gh, `git cherry
origin/<base> <branch>` lists commits and all are `-`. Then stop with a message that names the next free slug
(`<slug>-2`, with `--id <id>-2` for a fix). A run folder already in `origin/<base>` counts as merged, and an existing worktree is checked too (then: finish it first). An open pull request, or a branch with commits of its own, resumes as today.

**Finish (R-5).** `cmd_finish` refuses when `os.getcwd()` is in the worktree, with the `cd <main checkout>` line.
The skills put that `cd` before `finish`.

**Text (R-6).** `tickets.py <cmd> ... --stdin <<'EOF'`: `key: value` lines, where key is one of that command's
own text options (request, note, next, title, text, why, instead, stop); a value runs on until the next key. A
key counts only once (except `stop`), so a request that contains `request:` stays whole. Titles
and table cells fold newlines. Arguments keep working. The skills and rules use `--stdin` for text a person or Claude wrote.
Chosen over files (one more command, one more permission) and over single quotes (apostrophes).

**Checks (R-7).** New `scripts/checks.py <pr> [--minutes N]`: polls `gh pr view <n> --json
headRefOid,statusCheckRollup` until the pull request's head is the local HEAD and at least one check is
there (3 minutes, then exit 3 "no checks"), then until none is pending. Exit 0 passed, 1 failed (names and
links), 4 timed out (`ci.timeout_minutes`). Both rollup shapes count: CheckRun (`status`, `conclusion`) and StatusContext
(`state`). Skipped and neutral pass. Run with `run_in_background`; the Stop hook already rests while a background task runs.

**Subagents (R-8).** Current Claude Code starts them in the background and wakes the session. rules.md gets one
paragraph: start it, end the turn, go on when the result arrives; never poll, never do its work meanwhile. "Foreground" goes.

## Reads the repository right

- `never_on_host`: a sentence that forbids the host (no/never/don't ... on the host/locally/on your machine; only
  in/inside (a|the) container|docker) in English or Chinese. Fixtures for both directions.
- One suite once: `plain_form` drops `python3` vs `python`, `-v`, `-q`, a `-t .`, and spaces.
- `commands()`: pytest by `pytest.ini`, `conftest.py`, `[tool:pytest]` in setup.cfg, `[pytest]` in tox.ini, or requirements files;
  Gradle (`./gradlew test`, else `gradle test`), Maven (`./mvnw -q test`, else `mvn -q test`), .NET (`dotnet test`), Ruby
  (`bundle exec rspec` / `bundle exec rake test`), PHP (`composer test` when the script exists, else `vendor/bin/phpunit`).
- No verify entry and no CI command: doctor `warn` ("nothing proves a change works here"), passed on by preflight, named by init.
- No AI trailer in 10+ commits: `ai_attribution` "none" with medium confidence; `defaults` makes it `forbidden`.
- `rehearse.bash_hooks`: matcher as documented (exact list, or an unanchored regex); `if` as documented: the
  rule's tool must be Bash, its pattern matches a subcommand; when in doubt the hook runs.

- `environment.json` records the plugin version; when it differs, the commands hash is refreshed silently instead of reported (R-18b).

## Says it right

- `words.ts` keeps `en`, `zh-Hant`, `zh-Hans`; everything else falls to English. The five others are deleted, not
  switched off: git keeps them for the native reader. A test names the allowed languages.
- `flight.fresh`: `words` only when `flight.language` and the flight's language are the same language (`flight.language` null counts as English).
- Notices: `scripts/messages.py` holds each sentence of the start check in en, zh-Hant, zh-Hans; `task.py start
  --language` picks; other tags get English. Commands inside a sentence are never translated.
- `docs_language` and `merge.delete_branch` go; `notes` gets its reader (rules.md: read it at the start). Old profiles that hold
  the keys stay valid.

## README and demos

- `docs/demo/` holds `<lang>.svg`, `make.mjs` (Node 22.18+/24, no packages: Node strips the types itself, a resolve hook adds
  `.ts`) and `scenes.mjs` (the words around the strip). `make.mjs --check` fails when a file differs.
- The strip's pieces come from `strip()` with a fixed clock; each frame is a `<g>` shown by CSS keyframes
  (`steps`), text set per cell column so that fonts cannot shift the row. No script, no external font, so GitHub draws it in `<img>`.
- `tests/test_readme.py` compares the READMEs with README.md.

## Tests and CI
Every fix: a failing test first, in `tests/`, by subject. CI: the Python matrix, plus one Node job: `claude plugin validate .`, `claude
plugin test .`, `make.mjs --check`. No sign-in is needed for either (checked with an empty config folder in story E03-S02).

## Risks
- `gh pr view` for merged branches costs one call per start; offline falls back to `git cherry`.
- Rebinding the session on every stage: two sessions driving one run would swap it; the last one to record wins, which is right.
