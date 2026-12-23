# Commands that run without a click

Repositories guard risky commands with Claude Code hooks: a push that might land on the main
branch, a merge, an API call that might write. A guard cannot always tell a safe command from a
risky one, so it asks; with nobody at the computer, the run stops there until someone returns.
Write commands so a guard can see they are safe. `init` rehearsed these forms against this
repository's hooks (`sh {scripts}/run rehearse.py`); `doctor` repeats it.

| Instead of | Write |
|---|---|
| `cd <wt> && git ...` | `cd <wt>` as one command, then `git ...` as the next |
| `git push` | `git push -q -u origin HEAD:<task branch>`: the destination written out |
| `git push -f` after a rebase | `git push -q --force-with-lease origin HEAD:<task branch>` |
| `gh api "repos/o/r/$PATH"` | the whole path written literally: `gh api repos/o/r/branches/main`; for the comments on a pull request `sh {scripts}/run comments.py <n>` |
| `gh api ... -X POST/PATCH/PUT` for something `gh` has a command for | `gh pr comment`, `gh pr edit`, `gh pr ready` |
| `gh pr create` without a base | `gh pr create --draft --base <base> --head <task branch> --title '...' --body-file <file>` |
| text in double quotes: the shell runs `` ` `` and `$` in it | for `tickets.py`: `--stdin <<'END_OF_TEXT'` (rules, "Names used below"); a pull request's title: single quotes, and `’` for an apostrophe |
| `git rebase origin/<base>` after a fetch | `sh {scripts}/run task.py rebase`: it knows the run's own base |
| `gh pr checks <n> --watch` | `sh {scripts}/run checks.py <n>` in the background (rules §5) |
| a commit message that mentions merge or deploy commands | describe them in words: the guard reads heredocs too |
| a PR body passed inline | write it to a file with the file tool, then `--body-file <file>` |
| `cd` into a variable | `cd` into the absolute path, written out |

## Never

- Without the user's yes (rules §6): a merge, a push to the base branch, a deploy command, a paid call. No permission rule
  covers any of them, so they may still ask for a click. A merge through the API: not at all.
- Wrapping a push or a merge in a script so a guard cannot see it. A guard that is bypassed is
  worse than one that asks.
- Changing the repository's hooks or permission settings to make a run pass.

When a command still stops for a click, note it in the run's decisions log with `--review` and
the form that would avoid it, so the next `doctor` can be told.
