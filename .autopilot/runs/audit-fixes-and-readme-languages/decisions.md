# Decisions

Every call the team made without asking. **Review** marks the ones a person should confirm.

| ID | By | Decision | Why | Instead of | Review |
|---|---|---|---|---|---|
| D-1 | 🧭 Nora | One pull request for everything, one group of commits per story | the request names it all for one run | a pull request per area | no |
| D-2 | 🧭 Nora | README languages: English, Traditional and Simplified Chinese, Japanese, Korean, Spanish, French, German | the languages the strip had; each is reviewed by someone other than its writer, but not by a native speaker, and the page says so | Chinese and English only | **yes** |
| D-3 | 🎨 Mia | The strip keeps English and Chinese only; the five other languages are deleted, and init no longer translates phrases by itself | the user wants a strict review first, and nobody here is a native reader | keeping them switched off in the code | no |
| D-4 | 🎨 Mia | A demo in a language the strip does not speak shows the English strip | a demo must show what the reader will really get | translating the strip only for the picture | no |
| D-5 | 📐 Vivianne | Text goes to tickets.py on stdin (--stdin with a quoted heredoc) | the shell runs backticks and $ inside double quotes | files, or single quotes that break on an apostrophe | no |
| D-6 | 📐 Vivianne | A new script checks.py waits for CI | gh pr checks fails before the first check appears and cannot tell which head it saw | a retry loop written out in the skills | no |
| D-7 | 📐 Vivianne | Recommend no AI trailer when the last 10 or more commits have none | it is how the repository works; init shows it and the user can change it | allowed | **yes** |
| D-8 | 🛫 Bright | No version bump in this pull request | this repository releases in a pull request of its own | 0.4.0 here | no |
| D-9 | 📐 Vivianne | The scan only decides what it can tell with high certainty; init reads the rules files and settles the rest | every wider pattern found a new false match in review; Claude reads the files anyway | patterns for every wording | no |
