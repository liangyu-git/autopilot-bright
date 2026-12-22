---
id: E04-S01
title: English README, reference page and demo
status: done
epic: E04
depends: E03-S02
---

# E04-S01 English README, reference page and demo

## Story

The English page, the details behind it, and a demo drawn by the real strip.

## Acceptance criteria

- [ ] R-21 for English
- [ ] R-23 for English, looked at in light, dark, phone width and reduced motion
- [ ] R-24 with the mapping table

## Follows

README.md; hooks/flight/strip.ts; ux.md; design.md "README and demos".

## Plan

README.md short and complete, details in docs/reference.md, demo generator in docs/demo. Where each part of the old README went:

| Old section | Now |
|---|---|
| Intro, Install | README "What you get", "Install"; reference "Setting up" |
| Use | README "Use", "Update and remove"; reference "What each run does" |
| The flight strip | README "The plane", "Coming back, stopping, going on"; reference "The plane, in detail" |
| The team, What it will never do, Where things live | reference, same names |
| How a run stays unattended, Staying on track | reference, same names |
| Develop | reference "Develop" |
| Acknowledgements, License | README "More" |

Looked at in headless Chromium: 702 px and 360 px wide, en, fr, ja, ko, zh-Hant; the picture brings its own dark background, so light and dark pages show the same. Reduced motion: the landing frame, by CSS (checked in the file, not in a browser).

## Verification

Every Python test class (`python3 -m unittest discover -s tests`, split per class in parallel); `claude plugin validate .`; `claude plugin test .` when hooks/flight changed. `node docs/demo/make.mjs --check`.

- 2026-12-22T14:37 done: reviewed by the second audit, findings fixed
