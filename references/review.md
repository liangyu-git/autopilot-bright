# How the reviewer reviews

The reviewer (default 🔍 Charlie) never reviews from the conversation that wrote the code: the
review runs in a fresh subagent so it is not anchored on the author's reasoning.

1. Write the diff to the run folder's `tmp/`, which is never committed:
   `git diff origin/<base>...HEAD > <run folder>/tmp/review.diff` (for one story, the
   story's commits only).
2. Start one subagent with this brief, paths filled in, and wait for its report (rules §2; inside a
   subagent, with `run_in_background` false):

   > You are the reviewer. Read the change at `<diff file>` and the repository rules in
   > `<rules files, absolute paths>`. The change must do this: `<the story's acceptance criteria,
   > or the request>`. Report only real problems, each with the file and line, what goes wrong,
   > and the evidence you checked in the surrounding code: bugs, unmet acceptance criteria,
   > broken repository rules, missing or wrong tests, security issues (injection, secrets,
   > authorization), and code that duplicates something the repository already has. Do not
   > report style the repository's formatter handles. Review by reading only: do not edit,
   > build or run anything. Return a Markdown list, most serious first, at most 10 items.

3. Triage every finding: **fix** (real, in this change), **pre-existing** (real, not caused by
   this change: note it in the PR), or **reject** (wrong: say why in one line). The dev fixes
   what is real in one pass and runs verification again.
4. A change to authentication, payments, data deletion, migrations or anything security-related
   gets a second review pass after the fixes.
5. The PR's **Review** section lists: findings fixed, pre-existing, rejected with reasons.
