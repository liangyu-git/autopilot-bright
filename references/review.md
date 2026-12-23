# How the reviewer reviews

The reviewer (🔍) never reviews from the conversation that wrote the code: the
review runs in a fresh subagent so it is not anchored on the author's reasoning.

1. Write the diff to the run folder's `tmp/`, which is never committed:
   `git diff origin/<base>...HEAD > <run folder>/tmp/review.diff` (for one story, the
   story's commits only), as a command of its own. The folder is there: no `mkdir`.
2. Start one subagent with this brief, paths filled in, and wait for its report (rules §2):

   > You are the reviewer. Read the change at `<diff file>` and the repository rules in
   > `<rules files, absolute paths>`. The change must do this: `<the story's acceptance criteria,
   > or the request>`. Report only real problems, each with the file and line, what goes wrong,
   > and the evidence you checked in the surrounding code: bugs, unmet acceptance criteria,
   > broken repository rules, missing or wrong tests, security issues (injection, secrets,
   > authorization), and code that duplicates something the repository already has. Do not
   > report style the repository's formatter handles. Review by reading only: do not edit,
   > build or run anything. You stand in the repository: read with the file tools, or plain `git show`, `git log`,
   > `git ls-files`; never `git -C`, no scripts. Return a Markdown list, most serious first, at most 10 items.

3. Triage every finding: **fix** (real, in this change), **pre-existing** (real, not caused by
   this change: note it in the PR), or **reject** (wrong: say why in one line). The dev fixes
   what is real in one pass and runs verification again.
4. When the fixes changed what the code does (not only tests, texts or names), a fresh reviewer reads those commits alone: the same brief
   with their diff. One such pass, no third; what it finds is fixed and verified. A change to authentication, payments, data deletion,
   migrations or anything security-related gets the second pass over the whole change. A fix that CI or a teammate's comment
   asked for counts as such a fix.
5. The PR's **Review** section lists: findings fixed, pre-existing, rejected with reasons. Commits that came after the last
   review are named there, tests too.
