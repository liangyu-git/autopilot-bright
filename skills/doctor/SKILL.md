---
name: doctor
description: Checks that autopilot-bright can run unattended in the current repository - Python and git, the profile, the remote, gh sign-in, the worktree folder, verify tools, and a rehearsal of every command a run uses against the repository's hooks - and explains how to fix each problem. Use when the user asks to check autopilot, when a run stopped for a permission prompt, or after changing the repository's hooks or CI.
---

# Autopilot doctor

`{scripts}` is the `scripts` folder two levels above this skill's folder.

1. Run `python3 {scripts}/doctor.py`.
2. When `unattended` is not ok, run `python3 {scripts}/rehearse.py` and explain each `STOP`:
   which step of a run it would pause, which hook, and the fix (a profile change, a plainer
   command form, an allow rule via `python3 {scripts}/config.py permissions --apply`, or "this
   step needs a person by the repository's design").
3. Offer to make the fixes that change only autopilot's own files (the profile, the local
   permission rules). Never change the repository's hooks or shared settings.
4. Report in the user's language: what is fine, what is not, and the fix for each.
