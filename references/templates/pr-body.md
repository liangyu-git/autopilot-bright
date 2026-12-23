<!-- For somebody who has two minutes. Headings and text in the pull request's language (rules §4). Leave out every
section that would only say "none" or "no visible change"; Summary, Verification, and Not done when something is, are always
there. Every sentence is
checked: what an issue or a request does not say is not put into its mouth, and "failed before the change" is
said only of a test that ran against the base branch's code and failed. Say a thing once: a test named under Verification is not described again under Changes or Review. A small change is
half a screen: a fix of a few lines has Summary (with the bug and its cause in it, no sections of their own) and Verification, and only
what else a reader needs. When the repository has its own template (profile pr.template), its sections come first and answer what they ask;
below them only what they do not cover, not the same again. Mode-specific sections are marked. -->

## Summary
<What changed for the people who use it, in two or three sentences.>

<!-- fix mode -->
## Bug
<id, link, what the user saw, severity>

## Root cause
<Why it happened, with the file and line. The symptom is not the cause.>
<!-- /fix mode -->

## Screenshots
<Before and after, desktop and narrow, when anything visible changed. When it changed and there is no picture: why.>

## Changes
<What a reviewer looks at, by area, and shared code that others use. Not a list of commits: GitHub shows them.>

<!-- full mode -->
## Plan
<The PRD, epics and stories with their status, linked to the files in the run folder.>
<!-- /full mode -->

## Decisions
<The decisions of the run's decisions.md that a reader would question, those that still wait for the user first. A replaced one is
left out. With more than five, the rest inside <details>.>

## Verification
<Each verify command and its result; the CI result on the final head.>

## Review
<Reviewer findings: fixed, pre-existing, rejected with reasons. Nothing found: one line under Verification instead.>

## Docs
<What documentation changed; left out when none needed to.>

## Not done
<Anything of the request that was left out, skipped or blocked, and why. Not what other pull requests do.>

<!-- Not with ai_attribution forbidden: -->
---
<!-- in the pull request's language too: 「由 autopilot 製作：…」, 「由 autopilot 制作：…」, 「autopilot が作成：…」 -->
<sub>Made by autopilot: <roles that worked on it, as icon Name: the job, or the name the user gave>.</sub>
