---
name: full
description: Runs the whole team from an idea to one draft pull request with nobody at the computer - the PM writes a PRD and the advisor critiques it, the UX designer and architect decide the design, the product owner splits it into epics and stories, the developer builds every story with tests and an independent review each, then the captain verifies everything, opens the pull request with every decision logged, waits for CI and stops for the user's merge decision. Also handles change mode - feedback on a pull request a run opened, an overridden decision, a new requirement. Use when the user says "full autopilot", "run the whole chain", "write a PRD and build it", gives an idea bigger than one change, or sends feedback on a full run's pull request.
allowed-tools: Bash(sh ${CLAUDE_PLUGIN_ROOT}/scripts/run *), Read(/${CLAUDE_PLUGIN_ROOT}/**), Bash(gh auth status)
---

# Full: idea to pull request

`{scripts}` is `${CLAUDE_PLUGIN_ROOT}/scripts` and `{refs}` is `${CLAUDE_PLUGIN_ROOT}/references`.
With the Read tool, each path written out (a shell variable would wait for a click), read `{refs}/rules.md` first and check that this is the right place (its first section), then
`{refs}/team.md`, `{refs}/unattended.md` and `{refs}/review.md`. Follow them the whole way.
Prefix every message with the role speaking: `🛫 Captain: ...` while the captain does, `📋 PO: ...` in the PO's stage.

The captain conducts, and checkpoints every stage (rules §2). Each story is built and each review is done by a
subagent, one after another: the next starts when the report of the last is in.

When the request is feedback on a pull request a full run opened, go to **Change mode**.

## Stage 0: setup (captain)

- The slug, as the rules say ("Names used below"): `sh {scripts}/run task.py list` first. Then
  `sh {scripts}/run task.py start <slug> --language <the language the user writes in, e.g. en, zh-Hant, ja>`, and
  `cd <path>` as a command of its own; work there. When its answer names a `run`: go on with that one (rules,
  "The run"; stage `change`: **Change mode**, step 2).
- Otherwise `sh {scripts}/run tickets.py new --slug <slug> --mode full --language <the language the user writes in, e.g. en, zh-Hant, ja> --branch <branch> --base <base> --stdin (request: verbatim)`
- Read the profile's `rules_files`; skim the repository's structure and its README.
- Ask now for what only the user can allow (rules §6): they are still there. Nothing of that kind: no question.

## Stage 1: PRD (pm, advisor)

1. The PM explores what the product already does near this idea (screens, routes, modules,
   docs) and writes `prd.md` in the run folder from `{refs}/templates/prd.md`. Every
   requirement is testable. Unknown facts follow rules §3.
2. The advisor critiques it in a subagent: brief it with the PRD's path, the repository root,
   and: "List what this PRD gets wrong against the product as it exists: overlap with existing
   features, inconsistency with how similar things work today (name the file or screen),
   requirements that cannot be tested, missing states, scope that is too big for one pull
   request. Decide nothing. At most 10 points."
3. The PM answers every point in the PRD's **Advisor critique** section (accepted: what
   changed; declined: why) and logs scope decisions. Set the PRD's `status: ready`.
4. `tickets.py stage prd --next "Stage 2: UX and technical design"`.

## Stage 2: design (ux, architect)

- The UX designer writes `ux.md` when anything visible changes: screens and states (empty,
  loading, error, long text, narrow screens), interaction, copy, accessibility, following the
  repository's existing components and design tokens (name them). No visible change: log
  "no UX design needed" and skip.
- The architect writes `design.md`: the modules touched, data and API changes, shared code to
  change (with every caller), migrations, performance and security notes, and how it will be
  tested. Every endpoint or field used has a source (rules §3); list the ones that do not.
- Each non-obvious choice is a logged decision. `tickets.py stage design --next "Stage 3: epics and stories"`.

## Stage 3: plan (po)

- Epics: `tickets.py add epic --stdin (title)`; fill Goal, Requirements (the PRD's R-n it
  covers), Out of scope.
- Stories: `tickets.py add story --epic E01 [--depends E01-S01] --stdin (title)`. Each story is one
  reviewable slice that leaves the product working: Story, testable Acceptance criteria,
  **Follows** (the existing code it builds on, by path), Verification. Order them so the
  riskiest assumption is proved first.
- Check coverage: every PRD requirement is in at least one story; say so in each epic.
- Mark each story `ready` (or `blocked` with the reason when it needs a missing API or fact).
  When every story is blocked, skip to Stage 6 with a documents-only pull request that asks for
  what is missing. With `commit_artifacts` false there is nothing to commit, so no pull request: stop (rules, "Hard
  stops") with the missing facts, and the line that gives them, in the report.
- `tickets.py stage plan --next "Stage 4: build <first story id>"`. With `commit_artifacts` true, commit the run folder now, once for
  the PRD, the design and the plan, and push; the next time is in Stage 6.

## Stage 4: build (dev, reviewer)

`tickets.py stage build --next "Build <first story id>"`. Then, until `tickets.py next` prints `none`
(under it, `<id> waits for <ids>` names each story that waits for a blocked one: `tickets.py mark <id> blocked --note "waits for <ids>"`):

1. `tickets.py mark <id> in-progress`.
2. **Build** in a subagent (the dev): implement the story in the worktree following its
   Follows, write its tests, run the verify entries for the folders it touched, fix until they
   pass, commit in the profile's format (story id in the body, unless `commit.body` is `never`), push
   (`git push -q -u origin HEAD:<branch>`). It writes its plan and a short result into the
   story file.
3. `tickets.py mark <id> review`, then **review** in a second subagent (the reviewer), on the story's commits, per
   `{refs}/review.md`. The dev fixes what is real (another subagent call with the findings),
   verifies again, pushes.
4. `tickets.py mark <id> done --stdin (note: tests run, review result)`, or `blocked --stdin (note: why)`
   after three failed attempts. A blocked story never stops the others that do not depend on it.
5. `tickets.py stage build --next "Build <the next story id>"` (or "Stage 5" when none is left).

## Stage 5: verify everything (captain, reviewer)

- `tickets.py stage verify --next "Verify and review the whole branch, then stage 6"`.
- Run every verify entry on the whole branch. Fix what the branch broke.
- One whole-branch review (`{refs}/review.md` on `origin/<base>...HEAD`), mainly for what
  per-story reviews cannot see: duplication across stories, inconsistent naming, leftovers.
- Screenshots of every changed screen, taken and uploaded as in `quick` step 7.

## Stage 6: pull request (captain)

- Mark the PRD and every finished epic `done` (`status: done` in their headers),
  `tickets.py stage pr --next "Open the pull request, then CI"`, commit the run folder, push. This
  is the last commit (rules §2).
- Body from `{refs}/templates/pr-body.md` with the **Plan** section: the PRD, UX and design
  documents (linked to the files on the branch) and every story with its status. Decisions
  marked for review come first, each tagged with who should confirm it when the profile's
  `pr.mention` names people for that area.
- `gh pr create --draft --base <base> --head <branch> --title '<title><suffix>' --body-file <file>`;
  `tickets.py stage pr --pr <n> --next "Stage 7: CI on the final head of #<n>"`.

## Stage 7: CI (captain)

As `quick` step 9, with the table in rules §5; no commit.

## Stage 8: finish and report

`sh {scripts}/run task.py finish <slug>`, then `cd <checkout>` as a command of its own (rules §7). Report as rules §8 says: the PR link, what was
built (stories done, blocked, skipped), the decisions to review, verification and CI, then the
merge question (rules §6).

## Change mode

Input: the pull request (number or link) plus what changed: review comments on it, a decision
the user overrode ("D-4 should be X"), a changed requirement.

1. Resume as in Stage 0, with the pull request's slug: the run is at stage `change` now. Then
   `sh {scripts}/run task.py rebase`.
2. Collect the feedback: the user's message, and `sh {scripts}/run comments.py <n>` (reviews, comments,
   comments on single lines). Weigh it as rules §3 says; `gh pr view <n> --json body` shows what the pull request says now.
3. The owner of each point decides (team.md); an overridden decision is logged as a new decision
   that supersedes the old one ("supersedes D-4").
4. The PO replans: new stories for new work; a story whose decision changed gets a new story that
   lists the code it supersedes, and one acceptance criterion says that code is deleted.
5. Build them as Stage 4, verify as Stage 5. Then `tickets.py stage pr --pr <n> --next "Answer the review of #<n>, then CI"`,
   commit the run folder, push: the last commit (rules §2).
6. Update the PR body (Decisions, Plan, Verification), answer the review with one
   `gh pr comment <n> --body-file <file>` listing each point and what was done, then CI as
   Stage 7. Never dismiss or resolve someone's review yourself.
