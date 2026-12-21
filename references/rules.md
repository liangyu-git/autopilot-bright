# Rules for every run

These hold in `quick`, `full` and `fix`. The repository's own rules (the profile's `rules_files`)
win over this file wherever they differ.

## Names used below

- **The plugin root** is two folders above the skill's folder (the base directory the skill
  was loaded from). `{scripts}` is `<plugin root>/scripts`, `{refs}` is `<plugin root>/references`.
  Run scripts as `python3 {scripts}/<name>.py`, written out with the real absolute path.
- **The profile** is what `python3 {scripts}/config.py show` prints. Read it once at the start.
  No profile: stop and tell the user to run `/autopilot-bright:init`.
- **The task worktree** is the folder `task.py start` printed. All edits, commits and checks
  happen there; the user's own checkout is never touched.
- **The run** is the folder `tickets.py new` printed, inside the task worktree.
- **The team** is the profile's `team`; each role speaks as `icon Name` (or `[Name]` when the
  profile says `icons: ascii`). `{refs}/team.md` says who decides what.

## 1. Nobody is at the computer

The user started the run and walked away. From here to the pull request link:

- **Ask nothing.** A question a step would put to the user goes to the role that owns that kind
  of decision (`{refs}/team.md`). That role decides, and the decision is logged:
  `python3 {scripts}/tickets.py decide --by <role> --text "<decision>" --why "<why>" --instead "<what was not chosen>" [--review]`.
  `--review` marks a decision a person should confirm (a business fact, a product call that is
  costly to undo, a change to shared code). The PR lists the decisions log.
- **Write every command the way `{refs}/unattended.md` says**, so no repository hook stops the
  run for a click. The profile was rehearsed against this repository's hooks at init.
- **Hard stops are the only exception** (end of this file).

## 2. Decide, never invent facts

Roles decide scope, structure, design and implementation. A fact no one in the repository can
know is not invented:

- An API endpoint, field or response shape with no source (API docs the rules files name, a
  recorded real response, an existing call in the code) is never guessed or mocked. Skip the
  part that needs it, log the skip with `--review`, and list it under **Not done** in the PR.
- Any other unknown fact (a price, a legal text, a business number): the owner picks the safest
  reversible default, marks it `[ASSUMPTION]` where it is used, and logs it with `--review`.

## 3. Follow the repository

- Read every file in the profile's `rules_files` before the first edit. Find the closest
  existing implementation of the same kind of thing and follow it (same components, helpers,
  tests, wording). Name it in the PR.
- Reuse shared code. When the change needs shared code to change, change it there (never copy
  it into the feature) and log it with `--review` for the architect.
- **Commits** follow the profile's `commit`: its `style`, its `sections` in order, its
  `examples`. One commit does one thing; the run's documents (`output_dir`) are committed
  separately from code. `ai_attribution: forbidden` means no `Co-Authored-By` trailer, no
  "Generated with" line, no robot emoji.
- **Docs**: when behaviour, setup, configuration or architecture changes, update the profile's
  `docs_to_update` in the same pull request, or say in the PR why none changed.
- **Pull requests** use the profile's `pr`: draft until verified, `--base` always written, the
  title in the `pr.language` (`auto`: the language of the repository's recent PR titles) with
  `pr.title_suffix`, and `pr.template` sections when the repository has a template.

## 4. Verify for real

- Run every entry of the profile's `verify` in the task worktree (`cd <worktree>/<cwd> && <run>`).
  Read the output; a passing claim needs a passing run.
- When `ci.command` is set, run it once on the final head. When `ci.wait_for_checks` is true,
  wait for the pull request's checks (`gh pr checks <n> --watch --fail-fast`, at most
  `ci.timeout_minutes`).
- A failure in a file the branch does not touch is pre-existing: say so in the PR, do not fix
  it in this branch.
- An environment problem (a missing dependency, a tool that will not start) is fixed within the
  repository's own means: its install command, its containers, its setup script. Never install
  a global toolchain, never run a destructive cleanup (`docker system prune`, `rm -rf` outside
  the task worktree). Still broken after three distinct attempts: mark the story `blocked`
  with the error and carry on with the rest.
- Never claim what was not run. Say plainly when something was not checked in a browser.

## 5. Never cross these lines

- **Never merge, never deploy** unless the profile's `merge.policy` is `after-ci` and the user
  said so for this run; `deploy` is always `never` for autopilot.
- **No paid calls**: never set API keys, never call metered APIs, never run real jobs that cost
  money (`paid_calls: never`).
- Never push to the base branch; push only the task branch, with the destination written out.
- Never touch another person's branch, worktree, container or files.

## 6. Leave no mess

When the pull request is open and verified: `python3 {scripts}/task.py finish <slug>` (it
refuses while work is unpushed). Containers or caches the run started are stopped and removed by
the repository's own commands.

## Hard stops

Stop, say why in one paragraph, leave everything committed and pushed, and report:

- The request carries no change at all, or two readings of it would build different things and
  the wrong one is costly to undo (ask one question, with the recommended reading first).
- The work needs a secret, a paid call, production data, or a deploy to verify.
- `gh` is not signed in, or the remote refuses the push.
- Verification is still broken by the environment after the workarounds above, for every story.
