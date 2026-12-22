# Decisions

Every call the team made without asking. **Review** marks the ones a person should confirm.

| ID | By | Decision | Why | Instead of | Review |
|---|---|---|---|---|---|
| D-1 | 🧭 PM | One pull request for everything, one group of commits per story | the request names it all for one run | a pull request per area | no |
| D-2 | 🧭 PM | README languages: English, Traditional and Simplified Chinese, Japanese, Korean, Spanish, French, German | the languages the strip had; each is reviewed by someone other than its writer, but not by a native speaker, and the page says so | Chinese and English only | **yes** |
| D-3 | 🎨 UX Designer | The strip keeps English and Chinese only; the five other languages are deleted, and init no longer translates phrases by itself | the user wants a strict review first, and nobody here is a native reader | keeping them switched off in the code | no |
| D-4 | 🎨 UX Designer | A demo in a language the strip does not speak shows the English strip | a demo must show what the reader will really get | translating the strip only for the picture | no |
| D-5 | 📐 Architect | Text goes to tickets.py on stdin (--stdin with a quoted heredoc) | the shell runs backticks and $ inside double quotes | files, or single quotes that break on an apostrophe | no |
| D-6 | 📐 Architect | A new script checks.py waits for CI | gh pr checks fails before the first check appears and cannot tell which head it saw | a retry loop written out in the skills | no |
| D-7 | 📐 Architect | Recommend no AI trailer when the last 10 or more commits have none | it is how the repository works; init shows it and the user can change it | allowed | **yes** |
| D-8 | 🛫 Captain | No version bump in this pull request | this repository releases in a pull request of its own | 0.4.0 here | no |
| D-9 | 📐 Architect | The scan only decides what it can tell with high certainty; init reads the rules files and settles the rest | every wider pattern found a new false match in review; Claude reads the files anyway | patterns for every wording | no |
| D-10 | 🧭 PM | A run merges only when the user answers yes to the merge question, or with after-ci when they said so for that run; the rules, unattended.md and the reference now all say this | the report asks the question, but the rules forbade acting on the answer | never merging at all | **yes** |
| D-11 | 📐 Architect | In fix, the captain starts each worktree and launches one subagent per bug from inside it | a subagent cannot change its own folder for good, so parallel fixes landed in the user checkout | one subagent per area that changes folders itself | no |
| D-12 | 🧭 PM | The default name of each role is its job title, in English in every language (PM, Architect, ...); own names are set at init | the user asked for it during the run | the nine first names | no |
