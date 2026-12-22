---
id: E03-S01
title: Strip languages and notices
status: done
epic: E03
depends: E02-S01
---

# E03-S01 Strip languages and notices

## Story

The strip and the notices speak Chinese and English well, and nothing else.

## Acceptance criteria

- [x] R-15
- [x] R-16
- [x] R-17

## Follows

hooks/flight/words.ts, strip.ts, strip.test.tsx; scripts/flight.py; scripts/doctor.py `preflight`; scripts/hooks.py `told`; skills/init/SKILL.md step 4.

## Plan

- `scripts/messages.py`: each notice by its English sentence, in Traditional and Simplified Chinese; `Text` keeps template and values,
  so doctor.py goes on in English and only the start and the hook translate.
- `words.ts`: three languages, reviewed wording; `flight.fresh` keeps a person's own phrases for their language.
- One set of characters only Simplified has (none in Big5) in flight.py and strip.ts, a test compares them.
- `commands.ts`: a check ran when it stands where a command begins, outside quotes and heredocs.

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed.

### Result

- tests/test_language.py, tests/test_notices.py and new tests in strip.test.tsx failed first (the strip wording was changed before its tests).
- The row-width tests took 5 to 6 seconds on a machine with a quarter of a CPU and hit the five-second limit: this was the exit code 1 seen in Docker.
  They are one test per kind of flight now, and `cut` counts cells once.
- `start`'s refusals that tell Claude what to run next stay English: Claude reads them; the reasons inside them are translated.

- 2026-12-22T14:37 done: reviewed by the second audit, findings fixed
