---
id: E03-S02
title: Texts, keys and CI
status: done
epic: E03
depends: E03-S01
---

# E03-S02 Texts, keys and CI

## Story

No text promises too much, no setting does nothing, and CI runs every check there is.

## Acceptance criteria

- [x] R-18
- [x] R-19
- [x] R-20: both plugin commands run in CI without a sign-in

## Follows

scripts/config.py; skills/fix/SKILL.md; skills/update/SKILL.md; .claude-plugin/plugin.json; .github/workflows/test.yml.

## Plan

- Remove the two unread keys, give `notes` and `pr.draft` a rule, hold it with a test over every default key.
- Rewrite the sentence in fix step 4, the update steps, the manifest's promise.
- A `plugin` job in test.yml with a pinned Claude Code.

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.

### Result

- tests/test_profile_keys.py failed first; it also found `pr.draft`, which no rule used.
- `claude plugin validate .` and `claude plugin test .` ran in a node:24 container without a sign-in; the job itself runs first on the pull request.
- `node docs/demo/make.mjs --check` joins the `plugin` job with E04.

- 2026-12-22T14:37 done: reviewed by the second audit, findings fixed
