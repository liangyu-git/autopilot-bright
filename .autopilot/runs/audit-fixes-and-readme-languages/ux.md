# UX

## Strip and notices
Only the languages change: Chinese (Traditional, Simplified) and English. A request in another language gets the English
strip; the report and messages still follow the person's language.

## README (same order in every language)
1. Icon, name, one-line promise, language links, the demo.
2. What you get (three commands, one line each).
3. Install: two lines to paste, then set up once in the project.
4. Your first flight: one line to paste, what you will see.
5. Use: quick, full, fix, each with an example; feedback on a pull request; status, doctor, update.
6. The strip: how to read it.
7. While you are away / when you come back: what never happens, the report, stopping and going on.
8. When something is wrong: a short table (what you see, what to type).
9. Update and remove. 10. More: links to docs/. 11. License and thanks.

Commands, flags and file names are never translated. The example request is written in the page's language, since that is what a person would type.

## Demo (about 20 seconds, loops)
A terminal window, 100 columns: the person types `/autopilot:full <an idea>` in the page's language; the captain's
announcement; the working line names who does what; the strip boards, flies three stops, meets turbulence, holds for CI, lands with applause and two decisions waiting; the
last frame rests 4 seconds. Below the strip nothing else moves.
- Light and dark: the window is dark in both, with its own border, so it reads on either page.
- `prefers-reduced-motion`: the landing frame, still.
- Alt text in the page's language says what happens.
- Phones: the picture scales; the strip row must stay legible at 360 px wide or the demo uses fewer columns.
- In languages the strip does not speak, the demo shows the English strip: what the reader would really get.
