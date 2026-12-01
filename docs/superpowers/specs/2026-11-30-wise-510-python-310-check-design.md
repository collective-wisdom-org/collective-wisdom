# WISE-510: Require Python 3.10 and say so when python3 is older

**Status:** Shipped
**Ticket:** [#510](https://github.com/collective-wisdom-org/collective-wisdom/issues/510)
**Shipped:** in PR #514, as specified

## Goal

`./install.sh` stops with one readable line when `python3` is older than 3.10 or missing, instead of installing a team whose scripts then crash with a traceback. `README.md` says the scripts need Python 3.10 or newer.

## Today

- `agent-team/scripts/approval_policy.py` uses `sys.stdlib_module_names` (Python 3.10). On the macOS system `python3` (3.9.6) it fails on import, and so do `cos_approve_pr`, `cos_review_check`, `cos_sweep`, `merge_pr`, `pr_diff_delta`, `review_gate` and `review_scope`, which import it.
- `install.sh` calls plain `python3` (`mpython()`, the Stop hook it writes, `gantt_plugin.py`) and never checks the version. Its other refusals live at the top of `machine_install`, each one line on stderr with exit 1, before any write.
- `README.md` § Requirements says "Python 3 and `pytest`", and Quick start step 1 says "Python 3 and `pytest`".
- CI runs Python 3.12, so the suite never sees an old one.

## Change

1. `install.sh`, in `machine_install`, right after the `HOME` check and before any other check or write (so `--dry-run` refuses too):
   - Read the version with `python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])'`. That line runs on any Python, 2 included.
   - No `python3` on `PATH`, or the call fails: `Refusing: python3 was not found. The agent team needs Python 3.10 or newer as python3 on PATH. Install one (for example brew install python@3.12 or uv python install 3.12) and run ./install.sh again.` Exit 1.
   - Older than 3.10: `Refusing: python3 is 3.9, and the agent team needs Python 3.10 or newer. Install a newer one (for example brew install python@3.12 or uv python install 3.12), put it first on PATH as python3, and run ./install.sh again.` with the found version in place of `3.9`. Exit 1.
   - 3.10 or newer: nothing printed, the install runs as today.
   - The compare is done in bash on the major and minor numbers, so it never depends on the Python it is checking.
2. `README.md`: § Requirements and Quick start step 1 say "Python 3.10 or newer".
3. Test in `test_install_machine.py`, one table-driven test: a stub `python3` first on `PATH` that prints a given version (`2.7`, `3.9`), plus a case with no `python3` at all (a failing stub), each with and without `--dry-run`. Each run exits 1, prints the `Refusing: python3 ...` line naming the found version (or "not found"), shows no `Traceback`, and leaves `HOME` unchanged. The existing tests already prove that a 3.10-or-newer `python3` installs as before.

## Proof

- `python3 -I -m pytest -q agent-team/scripts` passes, including the new table.
- `shellcheck install.sh` is clean.
- A run of `./install.sh --dry-run` from a scratch clone with a stub `python3` that reports 3.9 first on `PATH` prints the refusal line and exits 1. The same dry run with the real `python3` prints the usual plan.

## Leaves out

- A version check inside each script, or in the skills that call `python3`. A machine that skips `install.sh` still gets the traceback; `install.sh` is the one documented entry point.
- Rewriting `approval_policy.py` to run on 3.9. The ticket asks for the requirement, not support for older Pythons.
- Picking a different interpreter (`python3.12`, `uv run`) when `python3` is old. Every call site uses `python3`, so `install.sh` checks that one.
- CI on more than one Python version.

## Calls I made

- A missing `python3` gets its own refusal line too. The ticket only names an old one, but a missing one crashes later in the same way, and the check costs one branch.
- The check refuses with exit 1, like the other `Refusing:` lines, and runs under `--dry-run` as well, so a dry run tells the user before a real one would.
- The fix hint names `brew install python@3.12` and `uv python install 3.12`. The ticket says "how to fix it" without naming a tool; these are the two common ones on macOS, where the old system Python lives.
- Quick start step 1 in `README.md` gets the same wording as § Requirements, since it repeats the requirement.
- This PR changes `install.sh`, which is on the approval and hands paths, so its merge waits for the user's approval.
