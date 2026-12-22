# Plan: a unittest command that runs with and without `__init__.py`

## Cause

`commands()` in `scripts/scan.py` always suggests `python3 -m unittest discover -s tests -t .`.
With `-t .`, unittest imports the tests as a package of the project, so a `tests` folder without
`__init__.py` fails with "Start directory is not importable".

## What was tried

| Project | `-s tests -t .` | `-s tests` |
|---|---|---|
| no `__init__.py` | fails | passes |
| `__init__.py` | passes | passes |
| `__init__.py`, `from .helpers import ...` | passes | fails |

No single command passes all three, so the scan picks by the presence of `__init__.py`.

## Change

- `scripts/scan.py`: add `-t .` only when the tests folder has `__init__.py`.
- `tests/test_scripts.py`, `ScanPartsTest`: build a small project of each kind, take the command
  the scan suggests and run it. Pattern: `test_worktrees_install_packages_and_have_no_spaces`,
  which calls `scan.commands(root)` on a temporary folder.

## Proof

The new tests fail on the old code for the project without `__init__.py`, and pass after the change.

## Docs and screenshots

None: the README does not describe the suggested command, and nothing visible changes.
