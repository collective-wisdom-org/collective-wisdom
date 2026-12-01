# WISE-513 plan: help agents find the team when adopting it in an existing repo

Spec: [design](../specs/2026-11-30-wise-513-adopt-discovery-design.md). Test command: `python3 -I -m pytest -q agent-team/scripts`.

## Task 1: install.sh and its test

- `install.sh` `machine_install`, after the `.claude/CLAUDE.md` and `.codex/AGENTS.md` loop: when `CODEX_HOME` is set, a relative path, a folder outside `$HOME` or a missing folder is a TODO and nothing is written; the same folder as `~/.codex` (links resolved) is skipped; an existing folder under `$HOME` gets the block through `mpython block`, with the loop's status handling.
- `test_install_machine.py`: the `install` helper drops `CODEX_HOME` from the inherited environment and takes an `env` override; one table-driven test over `CODEX_HOME` (unset, same as `~/.codex` and through a link, existing, missing, outside home, relative; written rows rerun with 0 changes).

## Task 2: the block, the skill and setup.md

- `agent-team/templates/machine-instruction.md`: what the team is, where it runs, and that `set up this repo` and `start the team` go to chief-of-staff.
- `chief-of-staff/SKILL.md` description: those two phrases trigger in any thread; the rest stay "in the Chief of Staff thread".
- `chief-of-staff/setup.md`: one sentence that setup runs in any thread at the root checkout, and the step 1 stop says how to get there.

## Task 3: docs

- `README.md`: a note for repos with another toolkit, a `### Try it locally` subsection, and `$CODEX_HOME/AGENTS.md` with the gateway rerun in § Install on a machine.
- `docs/agents/project.md` Security overlays row: add `$CODEX_HOME/AGENTS.md`.

## Task 4: verify

- Full test suite and `shellcheck install.sh tag-release.sh agent-team/scripts/*.sh`.
- A dry run with a temp home and `CODEX_HOME` needs a clone that is not a linked worktree; the test covers it from a throwaway clone.
