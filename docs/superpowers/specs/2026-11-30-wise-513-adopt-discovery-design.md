# WISE-513: Help agents find the team when adopting it in an existing repo

**Status:** Shipped
**Ticket:** [#513](https://github.com/collective-wisdom-org/collective-wisdom/issues/513)
**Shipped:** in PR #PRNUM, with differences: [as-built](../as-built/2026-11-30-wise-513-adopt-discovery.md)

## Goal

An agent asked to adopt the team in an existing repo finds it: Codex threads that T3 runs through a gateway see the machine instruction block, the block says what collective-wisdom is and which skill does setup, `set up this repo` reaches `chief-of-staff` `setup.md` in any thread, and `README.md` explains repos with another toolkit and a local trial.

## Today

- `install.sh` `machine_install` writes the block from `agent-team/templates/machine-instruction.md` into `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` (the `for f in .claude/CLAUDE.md .codex/AGENTS.md` loop, through `mpython block`). Codex reads `$CODEX_HOME/AGENTS.md`, and a gateway sets `CODEX_HOME` to its own folder, so those threads never see the block. Skills still load from `~/.agents/skills`.
- The block names `~/.collective-wisdom` but not what the team is, so an agent looked for a tool named collective-wisdom, found none, and said the team was not installed. It names `setup.md` only as the exception to "do not start its skills".
- The `chief-of-staff` description ends "in the Chief of Staff thread", for every phrase. In a plain thread a repo's own bootstrap skill matched "setup" first and wrote folders and `.gitignore` lines that had to be reverted.
- `setup.md` § Check the status stops when not at the root checkout on the target, without saying how to get there.
- `README.md` § Adopt in a repo assumes the setup PR. It says nothing on a repo with another toolkit or on trying the team first.
- `project_config._rows()` and `setup_repo.py status` read the working tree, so an untracked `docs/agents/project.md` reads as `set` and `start the team` runs. `approval_setting()`, `no_hands_setting()`, `review_after_conflict()` and `living_docs()` read only `origin/<target>` on purpose and fall back to `strict`, No Hands off, review after conflict `on`, and no living docs list.
- The Security overlays row in `docs/agents/project.md` lists `~/.codex/AGENTS.md` as the one Codex path `install.sh` writes.

## Change

1. **`install.sh`, `CODEX_HOME`.** After the existing block loop, when `CODEX_HOME` is set and non-empty, decide in this order (paths compared after resolving links, like `pwd -P`):
   - Not an absolute path: a TODO, nothing written.
   - Resolves to the same folder as `~/.codex`: nothing more (the loop already wrote it).
   - Resolves outside `$HOME`: a TODO naming the path and saying to add the block by hand (or set `CODEX_HOME` under the home folder and rerun), nothing written. `install.sh` keeps writing only under `$HOME`.
   - The folder does not exist: a TODO, nothing written (Codex itself needs the folder, and the installer creates no folders outside its listed paths).
   - Otherwise: `mpython block "$CODEX_HOME/AGENTS.md"` with the same template and the same status handling as the loop (`added|created|updated` counted and printed with the path shown through `tilde`, `invalid` a TODO).
   `install.sh` reads `CODEX_HOME` from its own environment. T3 sets the gateway's `CODEX_HOME` for its own Codex threads, not in the user's shell, so `README.md` says to run `CODEX_HOME=<that folder> ./install.sh` once when Codex runs through a gateway.
2. **`docs/agents/project.md` Security overlays.** Add `$CODEX_HOME/AGENTS.md` to the list of written paths, only when `CODEX_HOME` resolves to an existing folder under `$HOME`.
3. **The block** (`agent-team/templates/machine-instruction.md`, which also feeds `~/.claude/CLAUDE.md` and the Cursor rule). Rewrite it to say, in plain sentences:
   - collective-wisdom is not a tool, command or MCP server. It is a team of skills (such as chief-of-staff, ship-loop and kickoff-feature), subagents and scripts, installed at `~/.collective-wisdom`. It is installed when that path exists.
   - It runs only in a repo that has `docs/agents/project.md` (today's rule, kept word for word where it can be).
   - `set up this repo` and `start the team` go to the `chief-of-staff` skill (`setup.md` when the repo has no `docs/agents/project.md`), even in a repo that has its own setup or bootstrap skill. They may run in a repo without the file, only to do the setup.
   Keep it short: it loads into every session on the machine.
4. **`chief-of-staff` `SKILL.md` description.** `set up this repo` and `start the team` trigger in any thread, including a repo with its own setup skill. The other phrases keep "in the Chief of Staff thread".
5. **`chief-of-staff` `setup.md`.** One sentence near the top: setup runs in any thread at the app's root checkout on the merge target branch. The step 1 stop (not at the root checkout on the target) also tells the user to open a T3 thread on the app's root checkout and say `set up this repo` there; the thread that later says `start the team` becomes the Chief of Staff thread.
6. **`README.md` § Adopt in a repo.**
   - A note: in a repo with another agent toolkit, say `set up this repo` or `start the team` by name so it reaches the chief-of-staff skill and not the repo's own setup skill. The team adds only `docs/agents/project.md` and one `.gitignore` line, so it sits beside the other toolkit.
   - A `### Try it locally` subsection: copy `~/.collective-wisdom/templates/project.md` to `docs/agents/project.md`, fill its rows, and leave it uncommitted. What works: `start the team`, tickets, the ship loop and every script that reads the tracker, prefix, branch pattern and commands. What falls back, because these rows are read only from the committed file so a working-tree edit cannot change approvals: `Approval risk tolerance` reads `strict`, `No Hands` reads `off`, `Review after conflict resolution` reads `on`, and the docs check has no living docs list. To keep `.agent-team/` out of `git status` without touching `.gitignore`, add `.agent-team/` to `.git/info/exclude`. To adopt for good, commit the file through a PR (or say `set up this repo`).
   - In § Install on a machine, where the block's targets are listed: `$CODEX_HOME/AGENTS.md` too, with the gateway rerun line from item 1.
7. **Test.** One table-driven test in `agent-team/scripts/test_install_machine.py` over `CODEX_HOME`: unset; same folder as `~/.codex` (also through a link); an existing folder under the test home (block written, rerun says 0 changes); a missing folder under home (TODO, nothing written); a folder outside home (TODO, nothing written); a relative path (TODO). The `install` helper drops `CODEX_HOME` from the inherited environment so the other tests do not depend on the runner's shell.

## Calls I made

- **`CODEX_HOME` outside `$HOME` is refused with a TODO, not written.** The Security overlays rule says `install.sh` writes only under `$HOME`; the gateway folder seen so far is under `~/.config/`. Writing outside home would need its own security exception.
- **`install.sh` does not hunt for the gateway's folder.** It reads only `CODEX_HOME` from its environment, and `README.md` tells gateway users to pass it once. Guessing T3's gateway path would tie the installer to T3 internals.
- **A missing `CODEX_HOME` folder is a TODO, not created.** Codex needs it to exist anyway, and creating folders at an env-var path widens what the installer writes.
- **A rerun without `CODEX_HOME` leaves an earlier `$CODEX_HOME/AGENTS.md` block alone.** The installer keeps no record of past paths; the block is the same text and is replaced on the next run that names it.
- **Setup does not need a Chief of Staff thread.** `setup.md` already runs from any thread at the root checkout; only `start the team` makes a thread the Chief of Staff thread. So "tells the user how to start one, if setup needs one" becomes the step 1 stop text and one sentence, not a new check.
- **Only `set up this repo` and `start the team` widen to any thread.** `approve N`, `status` and the rest stay Chief of Staff thread only.
- **The block's new text also lands in `~/.claude/CLAUDE.md` and the Cursor rule**, since all three share one template. One text everywhere is simpler than a Codex-only variant.
- **No local mode for approvals** (out of scope in the ticket); the README states the fallbacks instead.
- **WISE-510 also edits `install.sh` and `README.md`.** Whichever merges second merges `origin/main` and resolves; the edits here are an appended block after the instruction loop and new README paragraphs, so overlap should be small.

## Proof

- `python3 -I -m pytest -q agent-team/scripts` passes, including the new `CODEX_HOME` table.
- `shellcheck install.sh` is clean.
- A dry run with a temp home: `HOME=<tmp> CODEX_HOME=<tmp>/.config/gw ./install.sh --dry-run` lists the `$CODEX_HOME/AGENTS.md` block, and with `CODEX_HOME=/tmp/elsewhere` lists the TODO and no write.

## Not proven

- A real Codex thread in T3 through a gateway picking up the block: this machine has no gateway `CODEX_HOME`. The test covers the file write; Codex reading `$CODEX_HOME/AGENTS.md` is Codex's documented behaviour.
- Skill routing of "set up this repo" in a repo with its own setup skill: description matching is the host model's choice and cannot be tested in this repo. The block and description both name the skill to raise the odds.

## Leaves out

- A local mode that reads approval settings from the working tree (ticket out of scope).
- Detecting T3's gateway folder automatically.
- Removing a stale block from an old `CODEX_HOME`.
- Changes to `setup_repo.py` or its checks.
